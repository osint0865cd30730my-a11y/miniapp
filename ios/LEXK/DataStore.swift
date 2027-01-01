import Foundation

/// Файли бази. Код застосунку (index.tpl.html) завжди береться з пакета;
/// дані — з пакета або, якщо їх оновлено, з теки Application Support.
final class DataStore {
    static let shared = DataStore()

    /// Файли, які вебчастина читає і які можна оновити окремо від застосунку.
    static let dataFiles = ["data.json", "kpk.json", "kk.json", "poshuk.json", "poshuk-vaks.json", "poshuk-beb.json",
                            "poshuk-dbr.json", "poshuk-npu.json", "kks-index.txt", "kks-cites.txt"]

    private struct BundleInfo: Decodable {
        let epoch: Double
    }

    private struct Meta: Codable {
        var fetched: Date
        var verified: Bool
        var signature: String
    }

    private let bundleWeb: URL
    private let root: URL
    private let lock = NSRecursiveLock()
    private let defaults = UserDefaults.standard
    private var current: URL { root.appendingPathComponent("current", isDirectory: true) }
    private var metaURL: URL { current.appendingPathComponent("meta.json") }

    /// Коли зібрано дані, що лежать у пакеті застосунку.
    let bundleBuilt: Date

    private init() {
        let resources = Bundle.main.resourceURL ?? Bundle.main.bundleURL
        bundleWeb = resources.appendingPathComponent("web", isDirectory: true)
        let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        var folder = support.appendingPathComponent("LEXK", isDirectory: true)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        // Завантажені дані можна отримати знову, тому в резервну копію iCloud вони не йдуть.
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        try? folder.setResourceValues(values)
        root = folder

        if let data = try? Data(contentsOf: bundleWeb.appendingPathComponent("build.json")),
           let info = try? JSONDecoder().decode(BundleInfo.self, from: data) {
            bundleBuilt = Date(timeIntervalSince1970: info.epoch)
        } else {
            bundleBuilt = .distantPast
        }
        // Після оновлення застосунку дані в пакеті можуть бути новішими за завантажені раніше.
        if let meta = readMeta(), meta.fetched <= bundleBuilt {
            removeUpdate()
        }
    }

    // MARK: Читання

    private func readMeta() -> Meta? {
        guard let data = try? Data(contentsOf: metaURL) else { return nil }
        return try? JSONDecoder().decode(Meta.self, from: data)
    }

    /// Чи показує застосунок завантажені дані, а не ті, що в пакеті.
    var usesUpdate: Bool {
        lock.lock(); defer { lock.unlock() }
        return readMeta() != nil
    }

    /// Завантажені дані ще жодного разу не запускалися в застосунку.
    var needsVerification: Bool {
        lock.lock(); defer { lock.unlock() }
        return readMeta().map { !$0.verified } ?? false
    }

    /// Дата даних, які зараз показує застосунок.
    var dataDate: Date {
        lock.lock(); defer { lock.unlock() }
        return readMeta()?.fetched ?? bundleBuilt
    }

    /// Мітка набору даних: змінюється з кожним оновленням.
    var stamp: String {
        String(Int(dataDate.timeIntervalSince1970))
    }

    /// Шлях до файлу вебчастини. Дані — спершу з оновлення, решта — лише з пакета.
    func url(for name: String) -> URL? {
        lock.lock(); defer { lock.unlock() }
        let fm = FileManager.default
        if Self.dataFiles.contains(name) {
            let updated = current.appendingPathComponent(name)
            if readMeta() != nil, fm.fileExists(atPath: updated.path) { return updated }
            let bundled = bundleWeb.appendingPathComponent(name)
            return fm.fileExists(atPath: bundled.path) ? bundled : nil
        }
        guard name.hasPrefix("fonts/"), name.hasSuffix(".woff2"), !name.contains("..") else { return nil }
        let font = bundleWeb.appendingPathComponent(name)
        return fm.fileExists(atPath: font.path) ? font : nil
    }

    /// Сторінка застосунку: код з пакета, у нього вставлено чинні дані.
    func indexHTML() -> Data? {
        guard let template = try? Data(contentsOf: bundleWeb.appendingPathComponent("index.tpl.html")),
              let dataURL = url(for: "data.json"),
              let data = try? Data(contentsOf: dataURL, options: .mappedIfSafe),
              let range = template.range(of: Data("<!--LEXK:DATA-->".utf8)) else { return nil }
        var page = Data(capacity: template.count + data.count)
        page.append(template[template.startIndex..<range.lowerBound])
        page.append(data)
        page.append(template[range.upperBound..<template.endIndex])
        return page
    }

    func positions() -> [Int: Position] {
        Position.load { self.url(for: $0) }
    }

    // MARK: Оновлення

    /// ETag файлів, які застосунок показує зараз: щоб сервер віддавав лише змінене.
    var etags: [String: String] {
        get { defaults.dictionary(forKey: "etags") as? [String: String] ?? [:] }
        set { defaults.set(newValue, forKey: "etags") }
    }

    /// Набір даних, який не запустився: повторно його не встановлюємо.
    var rejectedSignature: String {
        get { defaults.string(forKey: "rejectedSignature") ?? "" }
        set { defaults.set(newValue, forKey: "rejectedSignature") }
    }

    static func signature(of etags: [String: String]) -> String {
        etags.keys.sorted().map { "\($0)=\(etags[$0] ?? "")" }.joined(separator: ";")
    }

    /// Ставить завантажені файли на місце чинних. Файли, яких оновлення не зачепило, лишаються.
    func install(staged: [String: URL], etags newETags: [String: String]) throws {
        lock.lock(); defer { lock.unlock() }
        let fm = FileManager.default
        let next = root.appendingPathComponent("next", isDirectory: true)
        try? fm.removeItem(at: next)
        try fm.createDirectory(at: next, withIntermediateDirectories: true)
        for name in Self.dataFiles {
            let target = next.appendingPathComponent(name)
            if let fresh = staged[name] {
                try fm.moveItem(at: fresh, to: target)
            } else if readMeta() != nil, fm.fileExists(atPath: current.appendingPathComponent(name).path) {
                try fm.copyItem(at: current.appendingPathComponent(name), to: target)
            }
        }
        let meta = Meta(fetched: Date(), verified: false, signature: Self.signature(of: newETags))
        try JSONEncoder().encode(meta).write(to: next.appendingPathComponent("meta.json"), options: .atomic)
        try? fm.removeItem(at: current)
        try fm.moveItem(at: next, to: current)
        etags = newETags
    }

    /// Завантажені дані запустилися без помилок.
    func markVerified() {
        lock.lock(); defer { lock.unlock() }
        guard var meta = readMeta(), !meta.verified else { return }
        meta.verified = true
        try? JSONEncoder().encode(meta).write(to: metaURL, options: .atomic)
    }

    /// Завантажені дані не запустилися: повертаємося до даних із пакета.
    func rollback() {
        lock.lock(); defer { lock.unlock() }
        if let meta = readMeta() { rejectedSignature = meta.signature }
        removeUpdate()
    }

    private func removeUpdate() {
        try? FileManager.default.removeItem(at: current)
        defaults.removeObject(forKey: "etags")
    }

    /// Тимчасова тека для файлів, що завантажуються.
    func makeStagingFolder() throws -> URL {
        let staging = root.appendingPathComponent("staging", isDirectory: true)
        try? FileManager.default.removeItem(at: staging)
        try FileManager.default.createDirectory(at: staging, withIntermediateDirectories: true)
        return staging
    }
}
