import Foundation

/// Liest Umsatzzahlen über die Shopify Admin GraphQL API (`shopifyqlQuery`).
///
/// Braucht ein Admin-API-Token einer eigenen App im Shop (Einstellungen → Apps →
/// Apps entwickeln) mit dem Scope `read_reports`.
struct ShopifyService {
    let shopDomain: String   // z. B. 708icr-mw.myshopify.com
    let accessToken: String
    var apiVersion = "2026-10"

    enum ShopifyError: LocalizedError {
        case http(Int, String)
        case graphQL(String)
        case parse([String])
        case unexpected

        var errorDescription: String? {
            switch self {
            case .http(let code, let body): "Shopify antwortet mit \(code): \(body.prefix(160))"
            case .graphQL(let m): "Shopify: \(m)"
            case .parse(let e): "ShopifyQL: \(e.joined(separator: ", "))"
            case .unexpected: "Unerwartete Antwort von Shopify"
            }
        }
    }

    func weeklySales() async throws -> [WeekPoint] {
        try await query("FROM sales SHOW total_sales, orders TIMESERIES week SINCE -365d UNTIL today")
            .compactMap { row in
                guard let d = ShopifyDate.parse(row["week"] ?? "") else { return nil }
                return WeekPoint(weekStart: d, sales: num(row["total_sales"]), orders: Int(num(row["orders"])))
            }
            .sorted { $0.weekStart < $1.weekStart }
    }

    func salesBySource() async throws -> [SourceRow] {
        try await query("FROM sales SHOW total_sales, orders GROUP BY order_referrer_source, order_referrer_name SINCE -365d UNTIL today")
            .map { SourceRow(source: $0["order_referrer_source"] ?? "", name: $0["order_referrer_name"] ?? "",
                             sales: num($0["total_sales"]), orders: Int(num($0["orders"]))) }
    }

    func salesByChannel() async throws -> [ChannelRow] {
        try await query("FROM sales SHOW total_sales, orders GROUP BY sales_channel SINCE -365d UNTIL today")
            .map { ChannelRow(name: $0["sales_channel"] ?? "Unbekannt", sales: num($0["total_sales"]), orders: Int(num($0["orders"]))) }
    }

    // MARK: - Intern

    private func num(_ s: String?) -> Double { Double(s ?? "") ?? 0 }

    /// Führt eine ShopifyQL-Abfrage aus und gibt die Zeilen als Spaltenname → Text zurück.
    private func query(_ shopifyQL: String) async throws -> [[String: String]] {
        guard let url = URL(string: "https://\(shopDomain)/admin/api/\(apiVersion)/graphql.json") else { throw ShopifyError.unexpected }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.setValue(accessToken, forHTTPHeaderField: "X-Shopify-Access-Token")
        let body: [String: Any] = [
            "query": "query($q: String!) { shopifyqlQuery(query: $q) { tableData { columns { name dataType } rows } parseErrors } }",
            "variables": ["q": shopifyQL],
        ]
        req.httpBody = try JSONSerialization.data(withJSONObject: body)

        let (data, response) = try await URLSession.shared.data(for: req)
        let code = (response as? HTTPURLResponse)?.statusCode ?? 0
        guard (200..<300).contains(code) else { throw ShopifyError.http(code, String(decoding: data, as: UTF8.self)) }

        guard let json = try JSONSerialization.jsonObject(with: data) as? [String: Any] else { throw ShopifyError.unexpected }
        if let errors = json["errors"] as? [[String: Any]], let first = errors.first {
            throw ShopifyError.graphQL(first["message"] as? String ?? "Fehler")
        }
        guard let result = (json["data"] as? [String: Any])?["shopifyqlQuery"] as? [String: Any] else { throw ShopifyError.unexpected }
        if let parseErrors = result["parseErrors"] as? [String], !parseErrors.isEmpty { throw ShopifyError.parse(parseErrors) }
        guard let table = result["tableData"] as? [String: Any], let rows = table["rows"] as? [[String: Any]] else { return [] }

        return rows.map { row in
            row.mapValues { value in
                switch value {
                case let s as String: s
                case let n as NSNumber: n.stringValue
                default: ""
                }
            }
        }
    }
}
