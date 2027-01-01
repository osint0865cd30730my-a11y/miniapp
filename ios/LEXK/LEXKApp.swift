import BackgroundTasks
import CoreSpotlight
import SwiftUI

@main
struct LEXKApp: App {
    @UIApplicationDelegateAdaptor(AppDelegate.self) private var appDelegate
    @Environment(\.scenePhase) private var scenePhase
    @State private var model = AppModel.shared

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(model)
                .preferredColorScheme(.dark)
                .onOpenURL { url in
                    model.open(url: url)
                }
                .onContinueUserActivity(CSSearchableItemActionType) { activity in
                    // Позицію знайшли в системному пошуку iPhone.
                    if let code = activity.userInfo?[CSSearchableItemActivityIdentifier] as? String {
                        model.open(code: code)
                    }
                }
        }
        .onChange(of: scenePhase) { _, phase in
            switch phase {
            case .active:
                model.sceneBecameActive()
            case .background:
                BackgroundRefresh.schedule()
            default:
                break
            }
        }
        .backgroundTask(.appRefresh(Config.refreshTaskID)) {
            await BackgroundRefresh.run()
        }
    }
}

/// Фонова перевірка оновлень бази: iPhone сам вирішує, коли її запустити.
enum BackgroundRefresh {
    static func schedule() {
        let request = BGAppRefreshTaskRequest(identifier: Config.refreshTaskID)
        request.earliestBeginDate = Date(timeIntervalSinceNow: Config.backgroundInterval)
        try? BGTaskScheduler.shared.submit(request)
    }

    static func run() async {
        schedule()
        let outcome = await DataUpdater.shared.refresh(follow: Settings.follow)
        if case .updated(let diff) = outcome {
            Settings.lastCheck = Date()
            await Notifier.post(diff)
        }
    }
}
