import Foundation

// MARK: - Rohdaten

/// Umsatz einer Kalenderwoche aus Shopify (ShopifyQL `TIMESERIES week`).
struct WeekPoint: Identifiable, Hashable {
    var id: Date { weekStart }
    let weekStart: Date
    let sales: Double
    let orders: Int
}

/// Umsatz nach Herkunft einer Bestellung (order_referrer_source / _name).
struct SourceRow: Identifiable, Hashable {
    var id: String { source + "|" + name }
    let source: String
    let name: String
    let sales: Double
    let orders: Int

    var displayName: String {
        if name.isEmpty && source.isEmpty { return "Direkt / unbekannt" }
        guard !name.isEmpty else { return source.capitalized }
        return name.prefix(1).uppercased() + name.dropFirst()
    }
}

/// Umsatz nach Verkaufskanal (sales_channel).
struct ChannelRow: Identifiable, Hashable {
    var id: String { name }
    let name: String
    let sales: Double
    let orders: Int
}

/// Kennzahlen aus Commslayer.
struct SupportSnapshot: Hashable {
    /// Offene Tickets jetzt (gezählt über die Konversationsliste). `nil`, wenn nicht ladbar.
    var openTickets: Int?
    /// `true`, wenn beim Zählen die Seitenobergrenze erreicht wurde.
    var openTicketsCapped = false
    var createdTickets30d: Int
    var closedTickets30d: Int
    /// Median der Erstantwortzeit in Sekunden.
    var firstResponseSeconds: Double
}

/// Ein Mitarbeiter (Mensch oder KI-Agent) aus dem Commslayer-Agentenreport.
struct AgentRow: Identifiable, Hashable {
    let id: String
    let name: String
    let isAI: Bool
    let closedTickets: Int
    let ticketsReplied: Int
    /// 1–5, 0 = keine Bewertung.
    let avgCSAT: Double
}

// MARK: - Gesamtbild

struct DashboardSnapshot: Hashable {
    var weeks: [WeekPoint]
    var sources: [SourceRow]
    var channels: [ChannelRow]
    var support: SupportSnapshot?
    var agents: [AgentRow]

    // Umsatz (12 Monate, aus den Wochenwerten)
    var sales12m: Double { weeks.reduce(0) { $0 + $1.sales } }
    var orders12m: Int { weeks.reduce(0) { $0 + $1.orders } }
    var averageOrderValue: Double? { orders12m > 0 ? sales12m / Double(orders12m) : nil }

    /// Die letzten 4 Wochen (die laufende Woche zählt mit).
    var sales4w: Double { weeks.suffix(4).reduce(0) { $0 + $1.sales } }
    var salesPrev4w: Double { weeks.dropLast(4).suffix(4).reduce(0) { $0 + $1.sales } }
    var change4w: Double? { salesPrev4w > 0 ? (sales4w - salesPrev4w) / salesPrev4w : nil }

    var lastOrderWeek: Date? { weeks.last(where: { $0.orders > 0 })?.weekStart }

    // TikTok: ein TikTok-Verkaufskanal plus Shop-Bestellungen mit TikTok als Herkunft.
    private static func isTikTok(_ s: String) -> Bool { s.localizedCaseInsensitiveContains("tiktok") }
    var tiktokSales: Double {
        channels.filter { Self.isTikTok($0.name) }.reduce(0) { $0 + $1.sales }
            + sources.filter { Self.isTikTok($0.name) || Self.isTikTok($0.source) }.reduce(0) { $0 + $1.sales }
    }
    var tiktokOrders: Int {
        channels.filter { Self.isTikTok($0.name) }.reduce(0) { $0 + $1.orders }
            + sources.filter { Self.isTikTok($0.name) || Self.isTikTok($0.source) }.reduce(0) { $0 + $1.orders }
    }
    var tiktokShare: Double {
        let total = channels.reduce(0) { $0 + $1.sales }
        return total > 0 ? tiktokSales / total : 0
    }
}

// MARK: - Beispieldaten

extension DashboardSnapshot {
    /// Werte von Glyvera vom 03.12.2026 (Shopify Analytics, Commslayer). Nur für die Vorschau
    /// und solange keine Zugangsdaten hinterlegt sind; die App kennzeichnet sie als Beispiel.
    static let sample: DashboardSnapshot = {
        let raw: [(String, Double, Int)] = [
            ("2025-12-01", 0, 0), ("2025-12-08", 0, 0), ("2025-12-15", 0, 0), ("2025-12-22", 0, 0),
            ("2025-12-29", 0, 0), ("2026-01-05", 0, 0), ("2026-01-12", 0, 0), ("2026-01-19", 0, 0),
            ("2026-01-26", 0, 0), ("2026-02-02", 0, 0), ("2026-02-09", 0, 0), ("2026-02-16", 0, 0),
            ("2026-02-23", 0, 0), ("2026-03-02", 0, 0), ("2026-03-09", 0, 0), ("2026-03-16", 0, 0),
            ("2026-03-23", 0, 0), ("2026-03-30", 0, 1), ("2026-04-06", 89.55, 4), ("2026-04-13", 44.91, 1),
            ("2026-04-20", 29.85, 1), ("2026-04-27", 87.06, 3), ("2026-05-04", 0, 0), ("2026-05-11", 44.96, 1),
            ("2026-05-18", 88.75, 2), ("2026-05-25", 52.98, 1), ("2026-06-01", 82.70, 2), ("2026-06-08", 0, 0),
            ("2026-06-15", 75.98, 1), ("2026-06-22", 165.76, 3), ("2026-06-29", 0, 0), ("2026-07-06", 0, 0),
            ("2026-07-13", 0, 0), ("2026-07-20", 79.98, 1), ("2026-07-27", 134.67, 3), ("2026-08-03", 0, 0),
            ("2026-08-10", 134.97, 2), ("2026-08-17", 0, 0), ("2026-08-24", 189.96, 3), ("2026-08-31", 1880.07, 32),
            ("2026-09-07", 635.85, 9), ("2026-09-14", 0, 0), ("2026-09-21", 0, 0), ("2026-09-28", -32, 0),
            ("2026-10-05", 0, 0), ("2026-10-12", 0, 0), ("2026-10-19", 0, 0), ("2026-10-26", 0, 0),
            ("2026-11-02", 0, 0), ("2026-11-09", 0, 0), ("2026-11-16", 0, 0), ("2026-11-23", 0, 0),
            ("2026-11-30", 0, 0),
        ]
        let weeks = raw.compactMap { d, s, o in
            ShopifyDate.parse(d).map { WeekPoint(weekStart: $0, sales: s, orders: o) }
        }
        return DashboardSnapshot(
            weeks: weeks,
            sources: [
                SourceRow(source: "social", name: "facebook", sales: 1391.17, orders: 22),
                SourceRow(source: "", name: "shopglyvera", sales: 79.98, orders: 1),
                SourceRow(source: "", name: "", sales: 79.98, orders: 1),
                SourceRow(source: "social", name: "instagram", sales: 35.49, orders: 1),
            ],
            channels: [ChannelRow(name: "Online Store", sales: 1586.62, orders: 25)],
            support: SupportSnapshot(openTickets: 30, createdTickets30d: 0, closedTickets30d: 0, firstResponseSeconds: 0),
            agents: [AgentRow(id: "16054", name: "Leon", isAI: false, closedTickets: 0, ticketsReplied: 0, avgCSAT: 0)]
        )
    }()
}

enum ShopifyDate {
    private static let formatter: DateFormatter = {
        let f = DateFormatter()
        f.calendar = Calendar(identifier: .gregorian)
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = TimeZone(identifier: "UTC")
        f.dateFormat = "yyyy-MM-dd"
        return f
    }()
    static func parse(_ s: String) -> Date? { formatter.date(from: String(s.prefix(10))) }
    static func string(_ d: Date) -> String { formatter.string(from: d) }
}
