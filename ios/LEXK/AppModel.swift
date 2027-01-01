import Foundation
import Observation
import UIKit
import WebKit

struct SafariItem: Identifiable {
    let id = UUID()
    let url: URL
}

struct ShareItem: Identifiable {
    let id = UUID()
    let url: URL
    let title: String
}

/// Стан оболонки: вебчастина, посилання на екрани, оновлення бази.
@MainActor
@Observable
final class AppModel {
    static let shared = AppModel()

    /// Вебчастина запустилася й показала перший екран.
    var ready = false
    var safariItem: SafariItem?
    var shareItem: ShareItem?

    @ObservationIgnored private weak var webView: WKWebView?
    @ObservationIgnored private var pendingCode: String?
    @ObservationIgnored private var pendingToast: String?
    @ObservationIgnored private var loadedStamp = ""
    @ObservationIgnored private var watchdog: Task<Void, Never>?
    @ObservationIgnored private var checking = false

    private init() {
        #if DEBUG
        // Для знімків екранів у симуляторі: `simctl launch … -LEXKOpen pos-15734`.
        if let code = UserDefaults.standard.string(forKey: "LEXKOpen") { open(code: code) }
        #endif
    }

    // MARK: Вебчастина

    func attach(_ webView: WKWebView) {
        self.webView = webView
        load()
    }

    /// Завантажує сторінку застосунку з чинними даними.
    func load() {
        guard let webView else { return }
        let store = DataStore.shared
        ready = false
        loadedStamp = store.stamp

        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "uk_UA")
        formatter.dateFormat = "dd.MM.yyyy"
        let environment: [String: String] = [
            "version": Config.version,
            "dataDate": formatter.string(from: store.dataDate),
            "privacy": Config.privacyURL
        ]
        let controller = webView.configuration.userContentController
        controller.removeAllUserScripts()
        if let json = Self.json(environment) {
            controller.addUserScript(WKUserScript(source: "window.LEXK_ENV=\(json);", injectionTime: .atDocumentStart, forMainFrameOnly: true))
        }
        webView.load(URLRequest(url: Config.indexURL))

        // Оновлені дані ще не запускалися: якщо застосунок із ними не стартує, повертаємося до даних із пакета.
        watchdog?.cancel()
        if store.needsVerification {
            watchdog = Task { [weak self] in
                try? await Task.sleep(for: .seconds(20))
                guard !Task.isCancelled, let self, !self.ready else { return }
                self.rollback()
            }
        }
    }

    private func rollback() {
        watchdog?.cancel()
        DataStore.shared.rollback()
        load()
    }

    func handle(message: [String: Any]) {
        guard let type = message["t"] as? String else { return }
        switch type {
        case "ready":
            ready = true
            watchdog?.cancel()
            DataStore.shared.markVerified()
            Spotlight.reindexIfNeeded()
            if let code = pendingCode {
                pendingCode = nil
                run(code: code)
            }
            if let text = pendingToast {
                pendingToast = nil
                toast(text)
            }
            checkForUpdate(manual: false)
        case "error":
            if !ready, DataStore.shared.needsVerification { rollback() }
        case "state":
            let ids = (message["follow"] as? [Any] ?? []).compactMap { ($0 as? NSNumber)?.intValue }
            Settings.follow = Set(ids)
            let subs = message["subs"] as? [String: Any] ?? [:]
            Settings.notifyChanges = subs["changes"] as? Bool ?? false
            Settings.notifyIndented = subs["vidstup"] as? Bool ?? false
            Settings.notifyFresh = subs["fresh"] as? Bool ?? false
            if Settings.wantsNotifications {
                Task {
                    if !(await Notifier.ensureAuthorization()) {
                        self.toast("Сповіщення для LEX_K вимкнено в налаштуваннях iPhone")
                    }
                }
            }
        case "share":
            if let text = message["url"] as? String, let url = URL(string: text) {
                shareItem = ShareItem(url: url, title: message["title"] as? String ?? "LEX_K")
            }
        case "copy":
            if let text = message["text"] as? String { UIPasteboard.general.string = text }
        case "refresh":
            checkForUpdate(manual: true)
        default:
            break
        }
    }

    func toast(_ text: String) {
        guard let json = Self.json(text) else { return }
        webView?.evaluateJavaScript("window.LEXK_IOS&&window.LEXK_IOS.toast(\(json))", completionHandler: nil)
    }

    /// Жест «назад» від лівого краю екрана.
    func goBack() {
        webView?.evaluateJavaScript("window.LEXK_IOS&&window.LEXK_IOS.back()", completionHandler: nil)
    }

    // MARK: Посилання

    /// Посилання на екран застосунку: lexk://open/pos-15734, lexk://open/s-<код>.
    func open(url: URL) {
        guard url.scheme?.lowercased() == Config.linkScheme else { return }
        let code = url.pathComponents.last(where: { $0 != "/" }) ?? url.host ?? ""
        open(code: code)
    }

    func open(code: String) {
        guard code.range(of: "^[A-Za-z0-9_-]{1,2000}$", options: .regularExpression) != nil else { return }
        if ready { run(code: code) } else { pendingCode = code }
    }

    private func run(code: String) {
        webView?.evaluateJavaScript("window.LEXK_IOS&&window.LEXK_IOS.open('\(code)')", completionHandler: nil)
    }

    /// Зовнішнє посилання: сайти — у вбудованому Safari, Telegram та інші застосунки — у них самих.
    func openExternal(_ url: URL) {
        let scheme = url.scheme?.lowercased() ?? ""
        let host = url.host?.lowercased() ?? ""
        if scheme == Config.linkScheme {
            open(url: url)
        } else if (scheme == "https" || scheme == "http") && host != "t.me" && host != "telegram.me" {
            safariItem = SafariItem(url: url)
        } else if ["https", "http", "mailto", "tel", "tg"].contains(scheme) {
            UIApplication.shared.open(url)
        }
    }

    // MARK: Оновлення бази

    func sceneBecameActive() {
        // Поки застосунок був згорнутий, базу могло оновити фонове завдання.
        if webView != nil, DataStore.shared.stamp != loadedStamp {
            load()
        } else if ready {
            checkForUpdate(manual: false)
        }
    }

    func checkForUpdate(manual: Bool) {
        guard !checking else { return }
        if !manual, Date().timeIntervalSince(Settings.lastCheck) < Config.autoCheckInterval { return }
        checking = true
        Task {
            let outcome = await DataUpdater.shared.refresh(follow: Settings.follow)
            self.checking = false
            switch outcome {
            case .upToDate:
                Settings.lastCheck = Date()
                if manual { self.toast("База актуальна") }
            case .updated(let diff):
                Settings.lastCheck = Date()
                await Notifier.post(diff)
                if manual {
                    self.pendingToast = diff.added > 0 ? "Базу оновлено. Нових позицій: \(diff.added)" : "Базу оновлено"
                    self.load()
                }
                // Без запиту користувача екран не перезавантажуємо: нові дані з’являться після повернення в застосунок.
            case .failed:
                if manual { self.toast("Не вдалося перевірити оновлення. Перевірте з’єднання") }
            }
        }
    }

    private static func json(_ value: Any) -> String? {
        guard let data = try? JSONSerialization.data(withJSONObject: value, options: [.fragmentsAllowed]) else { return nil }
        return String(data: data, encoding: .utf8)
    }
}
