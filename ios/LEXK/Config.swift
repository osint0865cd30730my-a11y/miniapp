import Foundation

/// Сталі налаштування застосунку.
enum Config {
    /// Схема, за якою вебчастина вантажить свої файли з пакета застосунку.
    static let webScheme = "lexk-app"
    static let webHost = "local"
    /// Схема посилань на екрани застосунку: lexk://open/pos-15734.
    static let linkScheme = "lexk"
    static let refreshTaskID = "app.lexk.praktyka.refresh"
    /// Не частіше, ніж раз на стільки секунд, застосунок сам перевіряє оновлення бази.
    static let autoCheckInterval: TimeInterval = 3 * 3600
    static let backgroundInterval: TimeInterval = 6 * 3600

    static var indexURL: URL { URL(string: "\(webScheme)://\(webHost)/index.html")! }

    static var dataBase: URL {
        let value = Bundle.main.object(forInfoDictionaryKey: "LEXKDataBase") as? String
        return URL(string: value ?? "") ?? URL(string: "https://osint0865cd30730my-a11y.github.io/miniapp/")!
    }

    static var privacyURL: String {
        (Bundle.main.object(forInfoDictionaryKey: "LEXKPrivacyURL") as? String) ?? ""
    }

    static var version: String {
        let short = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? ""
        let build = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? ""
        return "\(short) (\(build))"
    }
}
