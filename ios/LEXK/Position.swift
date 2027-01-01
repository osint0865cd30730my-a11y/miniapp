import Foundation

/// Правова позиція ВС у тому обсязі, який потрібен оболонці: для сповіщень і пошуку Spotlight.
struct Position {
    let id: Int
    let title: String
    let thesis: String
    let mark: String
    let court: String
    let date: String
    let caseNumber: String

    /// Короткий текст для показу: теза бази, а якщо її немає — офіційний заголовок.
    var headline: String { thesis.isEmpty ? title : thesis }

    var subtitle: String {
        var parts = [court == "ВП" ? "Велика Палата ВС" : "ККС ВС"]
        let day = date.split(separator: "-").reversed().joined(separator: ".")
        if !day.isEmpty { parts.append(day) }
        if !caseNumber.isEmpty { parts.append("справа № \(caseNumber)") }
        return parts.joined(separator: " · ")
    }

    init?(json: [String: Any]) {
        guard let id = json["i"] as? Int else { return nil }
        self.id = id
        title = json["t"] as? String ?? ""
        thesis = json["h"] as? String ?? ""
        mark = json["m"] as? String ?? ""
        court = json["c"] as? String ?? ""
        let first = (json["d"] as? [[Any]])?.first ?? []
        date = first.count > 1 ? (first[1] as? String ?? "") : ""
        caseNumber = first.count > 2 ? (first[2] as? String ?? "") : ""
    }

    /// Усі позиції з файлів бази: основний набір і довантажувані kpk.json та kk.json.
    static func load(resolve: (String) -> URL?) -> [Int: Position] {
        var result: [Int: Position] = [:]
        for name in ["data.json", "kpk.json", "kk.json"] {
            guard let url = resolve(name),
                  let data = try? Data(contentsOf: url, options: .mappedIfSafe),
                  let root = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let list = root["p"] as? [[String: Any]] else { continue }
            for item in list {
                if let position = Position(json: item), result[position.id] == nil {
                    result[position.id] = position
                }
            }
        }
        return result
    }
}

extension String {
    /// Обрізає рядок до меж слова, щоб він вмістився у сповіщення чи рядок пошуку.
    func cut(to limit: Int) -> String {
        guard count > limit else { return self }
        let head = prefix(limit)
        if let space = head.lastIndex(of: " "), head.distance(from: head.startIndex, to: space) > limit * 6 / 10 {
            return String(head[..<space]) + "…"
        }
        return String(head) + "…"
    }
}
