import SwiftUI
import UIKit
import WebKit

/// Вебчастина застосунку: ті самі екрани, що в Telegram, але з пакета застосунку й без мережі.
struct WebContainer: UIViewRepresentable {
    let model: AppModel

    func makeCoordinator() -> WebCoordinator {
        WebCoordinator(model: model)
    }

    func makeUIView(context: Context) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.setURLSchemeHandler(AppSchemeHandler(), forURLScheme: Config.webScheme)
        configuration.userContentController.add(ScriptBridge(context.coordinator), name: "lexk")
        configuration.dataDetectorTypes = []

        let background = UIColor(red: 6 / 255, green: 7 / 255, blue: 6 / 255, alpha: 1)
        let webView = WKWebView(frame: .zero, configuration: configuration)
        webView.navigationDelegate = context.coordinator
        webView.uiDelegate = context.coordinator
        webView.isOpaque = false
        webView.backgroundColor = background
        webView.scrollView.backgroundColor = background
        webView.scrollView.contentInsetAdjustmentBehavior = .never
        webView.scrollView.keyboardDismissMode = .interactive
        webView.allowsLinkPreview = false
        #if DEBUG
        webView.isInspectable = true
        #endif

        let edge = UIScreenEdgePanGestureRecognizer(target: context.coordinator, action: #selector(WebCoordinator.edgeSwipe(_:)))
        edge.edges = .left
        edge.delegate = context.coordinator
        webView.addGestureRecognizer(edge)

        model.attach(webView)
        return webView
    }

    func updateUIView(_ uiView: WKWebView, context: Context) {}
}

/// Передає повідомлення вебчастини координатору, не утримуючи його.
@MainActor
final class ScriptBridge: NSObject, WKScriptMessageHandler {
    private weak var coordinator: WebCoordinator?

    init(_ coordinator: WebCoordinator) {
        self.coordinator = coordinator
    }

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, let body = message.body as? [String: Any] else { return }
        coordinator?.model.handle(message: body)
    }
}

@MainActor
final class WebCoordinator: NSObject, WKNavigationDelegate, WKUIDelegate, UIGestureRecognizerDelegate {
    let model: AppModel

    init(model: AppModel) {
        self.model = model
    }

    @objc func edgeSwipe(_ gesture: UIScreenEdgePanGestureRecognizer) {
        guard gesture.state == .ended, gesture.translation(in: gesture.view).x > 60 else { return }
        model.goBack()
    }

    func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer,
                           shouldRecognizeSimultaneouslyWith otherGestureRecognizer: UIGestureRecognizer) -> Bool {
        true
    }

    // Сторінка застосунку лишається на місці; усе інше відкривається зовні.
    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction) async -> WKNavigationActionPolicy {
        guard let url = navigationAction.request.url else { return .cancel }
        if url.scheme == Config.webScheme, navigationAction.targetFrame?.isMainFrame == true {
            return .allow
        }
        if navigationAction.navigationType == .linkActivated || navigationAction.targetFrame == nil {
            model.openExternal(url)
        }
        return .cancel
    }

    // target="_blank" і window.open.
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = navigationAction.request.url {
            model.openExternal(url)
        }
        return nil
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        model.load()
    }
}
