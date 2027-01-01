import SwiftUI
import WidgetKit

/// Позиція для віджета: з файлу widget.json, який збирає tools/build_ios.py.
struct WidgetPosition: Decodable {
    let i: Int
    let h: String
    let c: String
    let d: String
    let n: String

    var day: String { d.split(separator: "-").reversed().joined(separator: ".") }

    static let placeholder = WidgetPosition(i: 0, h: "Правова позиція Верховного Суду в кримінальних справах", c: "ККС ВС", d: "", n: "")

    static let all: [WidgetPosition] = {
        struct File: Decodable { let p: [WidgetPosition] }
        guard let url = Bundle.main.url(forResource: "widget", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let file = try? JSONDecoder().decode(File.self, from: data) else { return [] }
        return file.p
    }()

    /// Щодня інша позиція: порядковий номер дня вибирає її з переліку.
    static func forDay(_ date: Date) -> WidgetPosition {
        guard !all.isEmpty else { return placeholder }
        let day = Int(date.timeIntervalSince1970 / 86_400)
        return all[day % all.count]
    }
}

struct PositionEntry: TimelineEntry {
    let date: Date
    let position: WidgetPosition
}

struct PositionProvider: TimelineProvider {
    func placeholder(in context: Context) -> PositionEntry {
        PositionEntry(date: .now, position: .placeholder)
    }

    func getSnapshot(in context: Context, completion: @escaping (PositionEntry) -> Void) {
        completion(PositionEntry(date: .now, position: WidgetPosition.forDay(.now)))
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<PositionEntry>) -> Void) {
        let calendar = Calendar.current
        let today = calendar.startOfDay(for: .now)
        let entries = (0..<7).compactMap { offset -> PositionEntry? in
            guard let day = calendar.date(byAdding: .day, value: offset, to: today) else { return nil }
            return PositionEntry(date: day, position: WidgetPosition.forDay(day))
        }
        completion(Timeline(entries: entries, policy: .atEnd))
    }
}

struct PositionWidgetView: View {
    @Environment(\.widgetFamily) private var family
    let entry: PositionEntry

    private var link: URL? {
        URL(string: entry.position.i > 0 ? "lexk://open/pos-\(entry.position.i)" : "lexk://open/search")
    }

    private var caption: String {
        [entry.position.c, entry.position.day].filter { !$0.isEmpty }.joined(separator: " · ")
    }

    var body: some View {
        Group {
            switch family {
            case .accessoryRectangular:
                VStack(alignment: .leading, spacing: 1) {
                    Text("Позиція ВС")
                        .font(.caption2.weight(.bold))
                        .widgetAccentable()
                    Text(entry.position.h)
                        .font(.caption2)
                        .lineLimit(3)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            default:
                VStack(alignment: .leading, spacing: 6) {
                    HStack(spacing: 6) {
                        Text("LEX_K")
                            .font(.caption.weight(.heavy))
                            .foregroundStyle(Color.brandGold)
                        Text("Позиція ВС дня")
                            .font(.caption.weight(.semibold))
                            .foregroundStyle(.secondary)
                            .lineLimit(1)
                    }
                    Text(entry.position.h)
                        .font(family == .systemSmall ? .caption.weight(.semibold) : .subheadline.weight(.semibold))
                        .foregroundStyle(.white)
                        .lineLimit(family == .systemLarge ? 12 : family == .systemSmall ? 6 : 4)
                        .minimumScaleFactor(0.85)
                    Spacer(minLength: 0)
                    Text(caption)
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            }
        }
        .widgetURL(link)
        .containerBackground(for: .widget) {
            LinearGradient(colors: [Color.brandNight, Color.widgetBackground], startPoint: .topLeading, endPoint: .bottomTrailing)
        }
    }
}

struct PositionWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "LEXKPosition", provider: PositionProvider()) { entry in
            PositionWidgetView(entry: entry)
        }
        .configurationDisplayName("Позиція ВС дня")
        .description("Щодня інша правова позиція Верховного Суду в кримінальних справах.")
        .supportedFamilies([.systemSmall, .systemMedium, .systemLarge, .accessoryRectangular])
    }
}

@main
struct LEXKWidgetBundle: WidgetBundle {
    var body: some Widget {
        PositionWidget()
    }
}

extension Color {
    static let brandGold = Color(red: 1, green: 0.76, blue: 0.24)
    static let brandNight = Color(red: 0.07, green: 0.13, blue: 0.24)
    static let widgetBackground = Color(red: 6 / 255, green: 7 / 255, blue: 6 / 255)
}
