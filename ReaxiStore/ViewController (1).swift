import UIKit
import WebKit

class ViewController: UIViewController, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler {
    private var webView: WKWebView!
    private let otaManifestURL = "https://raw.githubusercontent.com/Hskdbdmj/ReaxiStore/main/manifest.json"
    private let session: URLSession = {
        let cfg = URLSessionConfiguration.default
        cfg.timeoutIntervalForRequest = 18
        cfg.timeoutIntervalForResource = 35
        cfg.requestCachePolicy = .reloadIgnoringLocalCacheData
        cfg.httpAdditionalHeaders = [
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 ReaxiStore/2.1"
        ]
        return URLSession(configuration: cfg)
    }()

    private var otaDir: URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first!
        let dir = base.appendingPathComponent("ReaxiStore", isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    override var preferredStatusBarStyle: UIStatusBarStyle {
        return .lightContent
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black

        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.preferences.javaScriptEnabled = true
        config.websiteDataStore = WKWebsiteDataStore.default()
        config.userContentController.add(self, name: "reaxiSigner")

        webView = WKWebView(frame: view.bounds, configuration: config)
        webView.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        webView.backgroundColor = .black
        webView.isOpaque = false
        webView.scrollView.backgroundColor = .black
        webView.scrollView.bounces = false
        webView.scrollView.contentInsetAdjustmentBehavior = .never
        webView.navigationDelegate = self
        webView.uiDelegate = self
        view.addSubview(webView)

        loadAppUI()

        NotificationCenter.default.addObserver(
            self,
            selector: #selector(appWillEnterForeground),
            name: UIApplication.willEnterForegroundNotification,
            object: nil
        )

        // Silent background OTA check shortly after launch (never blocks UI, zero popups)
        DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + 2.0) { [weak self] in
            self?.performSilentOTACheck(manifestURLString: self?.otaManifestURL ?? "")
        }
    }

    deinit {
        NotificationCenter.default.removeObserver(self)
    }

    @objc private func appWillEnterForeground() {
        DispatchQueue.global(qos: .utility).async { [weak self] in
            self?.performSilentOTACheck(manifestURLString: self?.otaManifestURL ?? "")
        }
    }

    private func ensureSeedAsset(named fileName: String, ext: String) {
        let dst = otaDir.appendingPathComponent("\(fileName).\(ext)")
        if !FileManager.default.fileExists(atPath: dst.path),
           let bundled = Bundle.main.url(forResource: fileName, withExtension: ext) {
            try? FileManager.default.copyItem(at: bundled, to: dst)
        }
    }

    private func loadAppUI() {
        let otaIndex = otaDir.appendingPathComponent("index.html")
        if FileManager.default.fileExists(atPath: otaIndex.path) {
            ensureSeedAsset(named: "apps_data", ext: "js")
            ensureSeedAsset(named: "apps", ext: "json")
            webView.loadFileURL(otaIndex, allowingReadAccessTo: otaDir)
            return
        }
        if let url = Bundle.main.url(forResource: "index", withExtension: "html") {
            webView.loadFileURL(url, allowingReadAccessTo: url.deletingLastPathComponent())
        }
    }

    // MARK: - Native JS Bridge (CORS-Free Silent Feed Sync + OTA Self-Update)

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.name == "reaxiSigner",
              let body = message.body as? [String: Any],
              let action = body["action"] as? String else {
            return
        }

        switch action {
        case "fetchFeed":
            guard let id = body["id"] as? String,
                  let urlStr = body["url"] as? String,
                  let url = URL(string: urlStr) else {
                return
            }
            fetchFeedNative(id: id, url: url)

        case "checkOTA":
            let manifestStr = (body["manifestUrl"] as? String) ?? otaManifestURL
            DispatchQueue.global(qos: .utility).async { [weak self] in
                self?.performSilentOTACheck(manifestURLString: manifestStr)
            }

        case "signLocal":
            let js = "window.__reaxiNativeDone && window.__reaxiNativeDone(false, {error: 'التوقيع المحلي يحتاج ربط شهادة (.p12) مع محرك zsign — استخدم وضع السيرفر للتثبيت المباشر الآن.'});"
            DispatchQueue.main.async { [weak self] in
                self?.webView.evaluateJavaScript(js, completionHandler: nil)
            }

        default:
            break
        }
    }

    private func fetchFeedNative(id: String, url: URL) {
        session.dataTask(with: url) { [weak self] data, response, error in
            guard let self = self else { return }
            var ok = false
            var payload = ""
            if error == nil,
               let http = response as? HTTPURLResponse,
               (200...299).contains(http.statusCode),
               let data = data,
               let text = String(data: data, encoding: .utf8) ?? String(data: data, encoding: .isoLatin1),
               !text.isEmpty {
                ok = true
                payload = text
            }
            self.sendFeedResult(id: id, ok: ok, text: payload)
        }.resume()
    }

    private func sendFeedResult(id: String, ok: Bool, text: String) {
        let encodedId = jsonStringLiteral(id)
        let encodedText = ok ? jsonStringLiteral(text) : "null"
        let js = "window.__reaxiFeedResult && window.__reaxiFeedResult(\(encodedId), \(ok ? "true" : "false"), \(encodedText));"
        DispatchQueue.main.async { [weak self] in
            self?.webView.evaluateJavaScript(js, completionHandler: nil)
        }
    }

    private func jsonStringLiteral(_ value: String) -> String {
        guard let data = try? JSONSerialization.data(withJSONObject: [value]),
              let arr = String(data: data, encoding: .utf8),
              arr.count >= 2 else {
            return "\"\""
        }
        return String(arr.dropFirst().dropLast())
    }

    private func performSilentOTACheck(manifestURLString: String) {
        guard let manifestURL = URL(string: manifestURLString) else { return }
        session.dataTask(with: manifestURL) { [weak self] data, response, error in
            guard let self = self,
                  error == nil,
                  let http = response as? HTTPURLResponse,
                  (200...299).contains(http.statusCode),
                  let data = data,
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
                return
            }

            let defaults = UserDefaults.standard
            let remoteCatalogVer = (json["catalogVersion"] as? Int) ?? 0
            let remoteUIVer = (json["uiVersion"] as? Int) ?? 0
            let localCatalogVer = defaults.integer(forKey: "rx_catalog_ver")
            let localUIVer = defaults.integer(forKey: "rx_ui_ver")

            // 1) Silently download newer apps.json catalog & hot-reload in JS
            if remoteCatalogVer > localCatalogVer,
               let appsUrlStr = json["appsUrl"] as? String,
               let appsUrl = URL(string: appsUrlStr) {
                self.downloadFileSilently(from: appsUrl, to: self.otaDir.appendingPathComponent("apps.json")) { ok in
                    if ok {
                        defaults.set(remoteCatalogVer, forKey: "rx_catalog_ver")
                        DispatchQueue.main.async {
                            self.webView.evaluateJavaScript("window.__reaxiCatalogUpdated && window.__reaxiCatalogUpdated();", completionHandler: nil)
                        }
                    }
                }
            }

            // 2) Silently download newer index.html UI (self-update on next launch)
            if remoteUIVer > localUIVer,
               let uiUrlStr = json["uiUrl"] as? String,
               let uiUrl = URL(string: uiUrlStr) {
                self.ensureSeedAsset(named: "apps_data", ext: "js")
                self.downloadFileSilently(from: uiUrl, to: self.otaDir.appendingPathComponent("index.html")) { ok in
                    if ok {
                        defaults.set(remoteUIVer, forKey: "rx_ui_ver")
                    }
                }
            }
        }.resume()
    }

    private func downloadFileSilently(from url: URL, to destination: URL, completion: @escaping (Bool) -> Void) {
        session.dataTask(with: url) { data, response, error in
            guard error == nil,
                  let http = response as? HTTPURLResponse,
                  (200...299).contains(http.statusCode),
                  let data = data,
                  data.count > 100 else {
                completion(false)
                return
            }
            let tmp = destination.appendingPathExtension("tmp")
            do {
                try data.write(to: tmp, options: .atomic)
                if FileManager.default.fileExists(atPath: destination.path) {
                    try FileManager.default.removeItem(at: destination)
                }
                try FileManager.default.moveItem(at: tmp, to: destination)
                completion(true)
            } catch {
                try? FileManager.default.removeItem(at: tmp)
                completion(false)
            }
        }.resume()
    }

    // MARK: - Navigation & Alerts

    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationAction: WKNavigationAction,
        decisionHandler: @escaping (WKNavigationActionPolicy) -> Void
    ) {
        guard let url = navigationAction.request.url else {
            decisionHandler(.allow)
            return
        }
        let scheme = (url.scheme ?? "").lowercased()

        // Allow direct OTA installation via itms-services://
        if scheme == "itms-services" || scheme == "tg" || scheme == "mailto" {
            UIApplication.shared.open(url, options: [:], completionHandler: nil)
            decisionHandler(.cancel)
            return
        }

        // Open Telegram or direct IPA downloads in Safari
        if scheme == "https" || scheme == "http" {
            let host = (url.host ?? "").lowercased()
            let path = url.path.lowercased()
            if host == "t.me" || path.hasSuffix(".ipa") || path.hasSuffix(".mobileconfig") {
                UIApplication.shared.open(url, options: [:], completionHandler: nil)
                decisionHandler(.cancel)
                return
            }
        }

        decisionHandler(.allow)
    }

    func webView(
        _ webView: WKWebView,
        runJavaScriptAlertPanelWithMessage message: String,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping () -> Void
    ) {
        let alert = UIAlertController(title: "Reaxi Store", message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "حسناً", style: .default) { _ in completionHandler() })
        present(alert, animated: true)
    }

    func webView(
        _ webView: WKWebView,
        runJavaScriptConfirmPanelWithMessage message: String,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping (Bool) -> Void
    ) {
        let alert = UIAlertController(title: "Reaxi Store", message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "إلغاء", style: .cancel) { _ in completionHandler(false) })
        alert.addAction(UIAlertAction(title: "تأكيد", style: .destructive) { _ in completionHandler(true) })
        present(alert, animated: true)
    }
}
