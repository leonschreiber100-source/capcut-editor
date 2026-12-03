import Foundation

/// Liest Support-Kennzahlen über die Commslayer Integration API.
///
/// Token: Commslayer → Settings → Integration tokens. Es läuft nach 90 Tagen ab.
/// Limit: 60 Anfragen pro Minute; die App braucht pro Aktualisierung nur wenige.
struct CommslayerService {
    let token: String
    var baseURL = URL(string: "https://app.commslayer.com/api/integration/v1")!

    enum CommslayerError: LocalizedError {
        case http(Int)
        case unexpected

        var errorDescription: String? {
            switch self {
            case .http(401): "Commslayer: Token fehlt, ist ungültig oder abgelaufen"
            case .http(403): "Commslayer: Dem Token fehlt eine Berechtigung"
            case .http(429): "Commslayer: Zu viele Anfragen, bitte gleich nochmal"
            case .http(let c): "Commslayer antwortet mit \(c)"
            case .unexpected: "Unerwartete Antwort von Commslayer"
            }
        }
    }

    /// Ticket-Kennzahlen der letzten 30 Tage plus offene Tickets jetzt.
    func support() async throws -> SupportSnapshot {
        let (from, to) = Self.last30Days()
        let json = try await get("reports/overview", query: [("from_date", from), ("to_date", to)])
        // Die Antwort kann zusätzlich in `data` verpackt sein.
        let root = (json["data"] as? [String: Any]) ?? json
        let overview = ((root["metrics"] as? [String: Any])?["data"] as? [String: Any])?["overview"] as? [String: Any]
            ?? (root["overview"] as? [String: Any]) ?? [:]
        func current(_ key: String) -> Double {
            ((overview[key] as? [String: Any])?["current"] as? NSNumber)?.doubleValue ?? 0
        }

        var snapshot = SupportSnapshot(
            openTickets: nil,
            createdTickets30d: Int(current("created_tickets")),
            closedTickets30d: Int(current("closed_tickets")),
            firstResponseSeconds: current("first_response_time")
        )
        if let (count, capped) = try? await openTicketCount() {
            snapshot.openTickets = count
            snapshot.openTicketsCapped = capped
        }
        return snapshot
    }

    /// Menschliche und KI-Agenten mit ihren Zahlen der letzten 30 Tage.
    func agents() async throws -> [AgentRow] {
        let (from, to) = Self.last30Days()
        let json = try await get("reports/agents", query: [("from_date", from), ("to_date", to)])
        let list = (json["agents"] as? [[String: Any]])
            ?? ((json["data"] as? [String: Any])?["agents"] as? [[String: Any]])
            ?? []
        return list.map { a in
            let id = (a["agent_id"] as? NSNumber)?.stringValue ?? (a["agent_id"] as? String) ?? UUID().uuidString
            return AgentRow(
                id: id,
                name: a["agent_name"] as? String ?? "Unbekannt",
                isAI: (a["agent_type"] as? String)?.lowercased().contains("ai") ?? id.hasPrefix("ai_agent"),
                closedTickets: (a["closed_tickets"] as? NSNumber)?.intValue ?? 0,
                ticketsReplied: (a["tickets_replied"] as? NSNumber)?.intValue ?? 0,
                avgCSAT: (a["avg_csat"] as? NSNumber)?.doubleValue ?? 0
            )
        }
    }

    // MARK: - Intern

    /// Zählt offene Konversationen seitenweise (100 pro Seite, höchstens 10 Seiten).
    private func openTicketCount() async throws -> (Int, Bool) {
        var count = 0
        var cursor: String?
        for _ in 0..<10 {
            var q = [("filter[status]", "open"), ("page[limit]", "100")]
            if let cursor { q.append(("page[after]", cursor)) }
            let json = try await get("conversations", query: q)
            count += (json["data"] as? [Any])?.count ?? 0
            cursor = (json["meta"] as? [String: Any])?["next_cursor"] as? String
            if cursor == nil || cursor?.isEmpty == true { return (count, false) }
        }
        return (count, true)
    }

    private func get(_ path: String, query: [(String, String)]) async throws -> [String: Any] {
        var comps = URLComponents(url: baseURL.appending(path: path), resolvingAgainstBaseURL: false)!
        comps.queryItems = query.map { URLQueryItem(name: $0.0, value: $0.1) }
        guard let url = comps.url else { throw CommslayerError.unexpected }
        var req = URLRequest(url: url)
        req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        let (data, response) = try await URLSession.shared.data(for: req)
        let code = (response as? HTTPURLResponse)?.statusCode ?? 0
        guard (200..<300).contains(code) else { throw CommslayerError.http(code) }
        guard let json = try JSONSerialization.jsonObject(with: data) as? [String: Any] else { throw CommslayerError.unexpected }
        return json
    }

    private static func last30Days() -> (String, String) {
        let to = Date()
        let from = Calendar(identifier: .gregorian).date(byAdding: .day, value: -30, to: to) ?? to
        return (ShopifyDate.string(from), ShopifyDate.string(to))
    }
}
