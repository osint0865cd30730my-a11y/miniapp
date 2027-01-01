import Foundation
import UserNotifications

/// Сповіщення про зміни в базі. Вони місцеві: застосунок сам порівнює стару й нову базу на iPhone.
enum Notifier {
    /// Просить дозвіл на сповіщення, якщо його ще не питали. Повертає, чи сповіщення дозволено.
    static func ensureAuthorization() async -> Bool {
        let center = UNUserNotificationCenter.current()
        let settings = await center.notificationSettings()
        switch settings.authorizationStatus {
        case .notDetermined:
            return (try? await center.requestAuthorization(options: [.alert, .sound, .badge])) ?? false
        case .denied:
            return false
        default:
            return true
        }
    }

    static func post(_ diff: UpdateDiff) async {
        guard Settings.wantsNotifications else { return }
        let settings = await UNUserNotificationCenter.current().notificationSettings()
        guard settings.authorizationStatus == .authorized || settings.authorizationStatus == .provisional else { return }

        if Settings.notifyChanges {
            for position in diff.changed.prefix(3) {
                let lead = position.mark == "modified" ? "У базі ВС з’явилася позначка про зміну позиції." : "Позначку позиції в базі ВС оновлено."
                await add(id: "changed-\(position.id)", title: "Зміна позиції № \(position.id), за якою ви стежите",
                          body: "\(lead) \(position.headline.cut(to: 140))", open: "pos-\(position.id)")
            }
        }
        if Settings.notifyIndented {
            for position in diff.indented.prefix(3) {
                await add(id: "indented-\(position.id)", title: "Верховний Суд відступив від попереднього висновку",
                          body: position.headline.cut(to: 180), open: "pos-\(position.id)")
            }
        }
        if Settings.notifyFresh, diff.added > 0 {
            await add(id: "fresh", title: "Базу LEX_K оновлено", body: "Нових позицій Верховного Суду: \(diff.added).", open: "search")
        }
    }

    private static func add(id: String, title: String, body: String, open: String) async {
        let content = UNMutableNotificationContent()
        content.title = title
        content.body = body
        content.sound = .default
        content.userInfo = ["open": open]
        let request = UNNotificationRequest(identifier: id, content: content, trigger: nil)
        try? await UNUserNotificationCenter.current().add(request)
    }
}
