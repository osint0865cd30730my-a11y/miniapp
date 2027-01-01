import Foundation

/// Те, що вебчастина повідомила оболонці: за якими позиціями стежить користувач і які сповіщення ввімкнув.
enum Settings {
    private static let defaults = UserDefaults.standard

    static var follow: Set<Int> {
        get { Set(defaults.array(forKey: "follow") as? [Int] ?? []) }
        set { defaults.set(Array(newValue).sorted(), forKey: "follow") }
    }

    static var notifyChanges: Bool {
        get { defaults.bool(forKey: "notifyChanges") }
        set { defaults.set(newValue, forKey: "notifyChanges") }
    }

    static var notifyIndented: Bool {
        get { defaults.bool(forKey: "notifyIndented") }
        set { defaults.set(newValue, forKey: "notifyIndented") }
    }

    static var notifyFresh: Bool {
        get { defaults.bool(forKey: "notifyFresh") }
        set { defaults.set(newValue, forKey: "notifyFresh") }
    }

    static var wantsNotifications: Bool { notifyChanges || notifyIndented || notifyFresh }

    static var lastCheck: Date {
        get { Date(timeIntervalSince1970: defaults.double(forKey: "lastCheck")) }
        set { defaults.set(newValue.timeIntervalSince1970, forKey: "lastCheck") }
    }

    static var spotlightStamp: String {
        get { defaults.string(forKey: "spotlightStamp") ?? "" }
        set { defaults.set(newValue, forKey: "spotlightStamp") }
    }
}
