import Foundation
import WebKit

/// Віддає вебчастині файли з пакета застосунку й теки оновлень за адресами lexk-app://local/…
final class AppSchemeHandler: NSObject, WKURLSchemeHandler {
    func webView(_ webView: WKWebView, start urlSchemeTask: WKURLSchemeTask) {
        guard let url = urlSchemeTask.request.url else {
            urlSchemeTask.didFailWithError(URLError(.badURL))
            return
        }
        var path = url.path
        while path.hasPrefix("/") { path.removeFirst() }
        if path.isEmpty { path = "index.html" }

        let body: Data?
        if path == "index.html" {
            body = DataStore.shared.indexHTML()
        } else if let file = DataStore.shared.url(for: path) {
            body = try? Data(contentsOf: file, options: .mappedIfSafe)
        } else {
            body = nil
        }

        let status = body == nil ? 404 : 200
        let payload = body ?? Data()
        let headers = [
            "Content-Type": Self.mimeType(for: path),
            "Content-Length": String(payload.count),
            "Cache-Control": "no-store"
        ]
        guard let response = HTTPURLResponse(url: url, statusCode: status, httpVersion: "HTTP/1.1", headerFields: headers) else {
            urlSchemeTask.didFailWithError(URLError(.cannotParseResponse))
            return
        }
        urlSchemeTask.didReceive(response)
        urlSchemeTask.didReceive(payload)
        urlSchemeTask.didFinish()
    }

    func webView(_ webView: WKWebView, stop urlSchemeTask: WKURLSchemeTask) {
        // Відповідь віддається одразу, тож зупиняти нічого.
    }

    private static func mimeType(for path: String) -> String {
        switch (path as NSString).pathExtension {
        case "html": return "text/html; charset=utf-8"
        case "json": return "application/json; charset=utf-8"
        case "txt": return "text/plain; charset=utf-8"
        case "woff2": return "font/woff2"
        default: return "application/octet-stream"
        }
    }
}
