import Foundation

/// Що змінилося в базі після оновлення — для сповіщень.
struct UpdateDiff {
    /// Позиції з «Мої підписки», у яких змінилася позначка бази ВС.
    var changed: [Position] = []
    /// Нові позиції, ухвалені з відступом від попереднього висновку.
    var indented: [Position] = []
    /// Скільки позицій додано.
    var added = 0
}

enum UpdateOutcome {
    case upToDate
    case updated(UpdateDiff)
    case failed
}

/// Завантажує оновлення бази з того самого сайту, який показує Telegram.
/// Береться лише дані: код застосунку лишається тим, що пройшов перевірку App Store.
actor DataUpdater {
    static let shared = DataUpdater()

    private struct Rejected: Error {}

    private let session: URLSession = {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.requestCachePolicy = .reloadIgnoringLocalCacheData
        configuration.timeoutIntervalForRequest = 30
        configuration.timeoutIntervalForResource = 180
        configuration.httpCookieStorage = nil
        configuration.httpShouldSetCookies = false
        return URLSession(configuration: configuration)
    }()

    private var running: Task<UpdateOutcome, Never>?

    /// Перевіряє оновлення. Якщо перевірка вже йде, чекає на її результат.
    func refresh(follow: Set<Int>) async -> UpdateOutcome {
        if let running { return await running.value }
        let task = Task { await self.run(follow: follow) }
        running = task
        let outcome = await task.value
        running = nil
        return outcome
    }

    private func run(follow: Set<Int>) async -> UpdateOutcome {
        let store = DataStore.shared
        do {
            let staging = try store.makeStagingFolder()
            defer { try? FileManager.default.removeItem(at: staging) }
            var etags = store.etags
            var staged: [String: URL] = [:]
            for name in DataStore.dataFiles {
                // Основні дані вбудовано в сторінку застосунку на сайті.
                let remote = name == "data.json" ? "index.html" : name
                var request = URLRequest(url: Config.dataBase.appendingPathComponent(remote))
                if let etag = etags[name] {
                    request.setValue(etag, forHTTPHeaderField: "If-None-Match")
                } else {
                    request.setValue(Self.httpDate(store.bundleBuilt), forHTTPHeaderField: "If-Modified-Since")
                }
                let (file, response) = try await session.download(for: request)
                defer { try? FileManager.default.removeItem(at: file) }
                guard let http = response as? HTTPURLResponse else { throw Rejected() }
                if http.statusCode == 304 { continue }
                guard http.statusCode == 200 else { throw Rejected() }
                let body = try Data(contentsOf: file, options: .mappedIfSafe)
                let data = try Self.validated(name: name, body: body)
                let target = staging.appendingPathComponent(name)
                try data.write(to: target, options: .atomic)
                staged[name] = target
                etags[name] = http.value(forHTTPHeaderField: "ETag") ?? ""
            }
            guard !staged.isEmpty else { return .upToDate }
            // Той самий набір уже пробували, і застосунок із ним не запустився.
            guard DataStore.signature(of: etags) != store.rejectedSignature else { return .upToDate }

            let before = store.positions()
            let after = Position.load { staged[$0] ?? store.url(for: $0) }
            try store.install(staged: staged, etags: etags)
            return .updated(Self.diff(before: before, after: after, follow: follow))
        } catch {
            return .failed
        }
    }

    /// Перевіряє завантажений файл і повертає те, що треба зберегти.
    private static func validated(name: String, body: Data) throws -> Data {
        if name == "data.json" {
            let open = Data("<script id=\"data\" type=\"application/json\">".utf8)
            let close = Data("</script>".utf8)
            guard let start = body.range(of: open),
                  let end = body.range(of: close, in: start.upperBound..<body.endIndex) else { throw Rejected() }
            let data = body.subdata(in: start.upperBound..<end.lowerBound)
            guard let root = try JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let positions = root["p"] as? [[String: Any]], positions.count >= 500,
                  root["e"] is String else { throw Rejected() }
            return data
        }
        if name.hasSuffix(".json") {
            guard try JSONSerialization.jsonObject(with: body) is [String: Any] else { throw Rejected() }
            return body
        }
        // Текстові переліки: не порожні й не сторінка з помилкою.
        guard body.count > 1000, body.first != UInt8(ascii: "<") else { throw Rejected() }
        return body
    }

    private static func diff(before: [Int: Position], after: [Int: Position], follow: Set<Int>) -> UpdateDiff {
        var diff = UpdateDiff()
        guard !before.isEmpty else { return diff }
        for id in follow.sorted() {
            if let old = before[id], let new = after[id], old.mark != new.mark, !new.mark.isEmpty {
                diff.changed.append(new)
            }
        }
        let fresh = after.values.filter { before[$0.id] == nil }
        diff.added = fresh.count
        diff.indented = fresh.filter { $0.mark == "indented" }.sorted { $0.date > $1.date }
        return diff
    }

    private static func httpDate(_ date: Date) -> String {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = TimeZone(identifier: "GMT")
        formatter.dateFormat = "EEE, dd MMM yyyy HH:mm:ss 'GMT'"
        return formatter.string(from: date)
    }
}
