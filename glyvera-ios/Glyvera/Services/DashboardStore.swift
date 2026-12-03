import Foundation
import Observation

/// Hält die Zahlen des Dashboards und lädt sie aus Shopify und Commslayer.
@MainActor
@Observable
final class DashboardStore {
    enum Key {
        static let shopDomain = "shopDomain"
        static let shopifyToken = "shopifyToken"
        static let commslayerToken = "commslayerToken"
    }

    private(set) var snapshot: DashboardSnapshot = .sample
    /// `true`, solange Beispielwerte angezeigt werden (keine Zugangsdaten).
    private(set) var isSample = true
    private(set) var isLoading = false
    private(set) var lastUpdated: Date?
    private(set) var errors: [String] = []

    var shopDomain: String { KeychainStore.get(Key.shopDomain) }
    var hasShopify: Bool { !shopDomain.isEmpty && !KeychainStore.get(Key.shopifyToken).isEmpty }
    var hasCommslayer: Bool { !KeychainStore.get(Key.commslayerToken).isEmpty }

    func saveCredentials(shopDomain: String, shopifyToken: String?, commslayerToken: String?) {
        KeychainStore.set(Self.normalize(domain: shopDomain), for: Key.shopDomain)
        if let shopifyToken { KeychainStore.set(shopifyToken.trimmingCharacters(in: .whitespacesAndNewlines), for: Key.shopifyToken) }
        if let commslayerToken { KeychainStore.set(commslayerToken.trimmingCharacters(in: .whitespacesAndNewlines), for: Key.commslayerToken) }
    }

    func refresh() async {
        guard !isLoading else { return }
        guard hasShopify || hasCommslayer else {
            snapshot = .sample
            isSample = true
            errors = []
            return
        }
        isLoading = true
        defer { isLoading = false }

        var next = DashboardSnapshot(weeks: [], sources: [], channels: [], support: nil, agents: [])
        var problems: [String] = []

        if hasShopify {
            let shop = ShopifyService(shopDomain: shopDomain, accessToken: KeychainStore.get(Key.shopifyToken))
            async let weeks = shop.weeklySales()
            async let sources = shop.salesBySource()
            async let channels = shop.salesByChannel()
            do {
                next.weeks = try await weeks
                next.sources = try await sources
                next.channels = try await channels
            } catch {
                problems.append(error.localizedDescription)
            }
        } else {
            problems.append("Shopify ist nicht verbunden.")
        }

        if hasCommslayer {
            let cs = CommslayerService(token: KeychainStore.get(Key.commslayerToken))
            do { next.support = try await cs.support() } catch { problems.append(error.localizedDescription) }
            do { next.agents = try await cs.agents() } catch { problems.append(error.localizedDescription) }
        } else {
            problems.append("Commslayer ist nicht verbunden.")
        }

        snapshot = next
        isSample = false
        errors = problems
        lastUpdated = .now
    }

    private static func normalize(domain: String) -> String {
        var d = domain.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        for prefix in ["https://", "http://"] where d.hasPrefix(prefix) { d.removeFirst(prefix.count) }
        while d.hasSuffix("/") { d.removeLast() }
        return d
    }
}
