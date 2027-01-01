import CoreSpotlight
import Foundation
import UniformTypeIdentifiers

/// Позиції ВС у системному пошуку iPhone: знайдена позиція відкривається в застосунку.
enum Spotlight {
    static let domain = "positions"

    static func reindexIfNeeded() {
        let stamp = DataStore.shared.stamp + "-" + Config.version
        guard Settings.spotlightStamp != stamp, CSSearchableIndex.isIndexingAvailable() else { return }
        Task.detached(priority: .utility) {
            let positions = DataStore.shared.positions()
            guard !positions.isEmpty else { return }
            let items = positions.values.map { position -> CSSearchableItem in
                let attributes = CSSearchableItemAttributeSet(contentType: UTType.text)
                attributes.title = position.headline.cut(to: 120)
                attributes.contentDescription = position.subtitle + (position.thesis.isEmpty ? "" : "\n" + position.title.cut(to: 200))
                attributes.keywords = ["Верховний Суд", "правова позиція", position.caseNumber, "ПП \(position.id)"].filter { !$0.isEmpty }
                return CSSearchableItem(uniqueIdentifier: "pos-\(position.id)", domainIdentifier: Spotlight.domain, attributeSet: attributes)
            }
            let index = CSSearchableIndex.default()
            do {
                try await index.deleteSearchableItems(withDomainIdentifiers: [Spotlight.domain])
                var start = 0
                while start < items.count {
                    let end = min(start + 400, items.count)
                    try await index.indexSearchableItems(Array(items[start..<end]))
                    start = end
                }
                Settings.spotlightStamp = stamp
            } catch {
                // Пошук Spotlight — додаткова зручність: спробуємо ще раз після наступного запуску.
            }
        }
    }
}
