import SwiftUI
import Charts

/// Übersicht. Functional layer: navigation bar with system toolbar items (glass).
/// Content layer: backdrop, greeting, material cards, chart.
struct OverviewScreen: View {
    @Environment(DashboardStore.self) private var store
    @State private var showSettings = false

    private var s: DashboardSnapshot { store.snapshot }

    var body: some View {
        ZStack {
            GlyveraBackdrop()

            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    header
                    if store.isSample { sampleCard }
                    if !store.isSample && !store.errors.isEmpty { errorCard }
                    kpiCard
                    chartCard
                    TikTokCard(snapshot: s)
                    ConnectionsCard()
                }
                .padding(.horizontal)
                .padding(.bottom, 24)
            }
            .scrollIndicators(.hidden)
            .refreshable { await store.refresh() }
        }
        .navigationTitle("Glyvera")
        .navigationBarTitleDisplayMode(.inline)
        .minimizingNavigationBarOnScroll()
        .toolbar { SettingsToolbar(showSettings: $showSettings) }
        .sheet(isPresented: $showSettings) { SettingsSheet() }
    }

    // MARK: Header

    private var header: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(Date.now.formatted(.dateTime.weekday(.wide).day().month(.wide).locale(Locale(identifier: "de_DE"))))
                .font(.subheadline)
                .foregroundStyle(Color.strongSecondary)
            Text("Guten Tag, Leon")
                .font(.system(.largeTitle, design: .default, weight: .light))
            Text(leadText)
                .font(.subheadline)
                .foregroundStyle(Color.strongSecondary)
        }
        .padding(.top, 8)
        .accessibilityElement(children: .combine)
    }

    private var leadText: String {
        var t = "Letzte 4 Wochen: \(Fmt.euro(s.sales4w)) Umsatz"
        if let c = s.change4w { t += ", \(Fmt.signedPercent(c)) ggü. den 4 Wochen davor" }
        if let w = s.lastOrderWeek { t += ". Letzte Woche mit Bestellung: ab \(Fmt.week(w))." }
        return t
    }

    // MARK: Hinweise

    private var sampleCard: some View {
        Card(tint: .blue) {
            CardHeader(title: "Beispieldaten", symbol: "sparkles", color: .blue)
            Text("Du siehst Glyveras Zahlen vom 3. Dezember 2026. Hinterlege deinen Shopify- und Commslayer-Zugang, damit die App live lädt.")
                .font(.subheadline)
            Button("Zugang einrichten") { showSettings = true }
                .buttonStyle(.borderedProminent)       // a control inside content: standard style, not glass
                .buttonBorderShape(.capsule)
        }
    }

    private var errorCard: some View {
        Card(tint: .orange) {
            CardHeader(title: "Nicht alles geladen", symbol: "exclamationmark.triangle.fill", color: .orange)
            ForEach(store.errors, id: \.self) { e in
                Label(e, systemImage: "minus").font(.footnote)
            }
        }
    }

    // MARK: Kennzahlen

    private var kpiCard: some View {
        Card {
            CardHeader(title: "Überblick", symbol: "chart.bar.fill", color: .blue, note: "Shopify · 12 Monate")
            Grid(alignment: .leading, horizontalSpacing: 16, verticalSpacing: 16) {
                GridRow {
                    Metric(label: "Umsatz", value: Fmt.euro(s.sales12m), large: true)
                    Metric(label: "Bestellungen", value: Fmt.int(s.orders12m), large: true)
                }
                GridRow {
                    Metric(label: "Ø Bestellwert", value: s.averageOrderValue.map { Fmt.euro($0) } ?? "–")
                    Metric(label: "Letzte 4 Wochen", value: Fmt.euro(s.sales4w),
                           detail: changeDetail, detailColor: changeColor)
                }
            }
        }
    }

    private var changeDetail: String {
        if let c = s.change4w { return "\(Fmt.signedPercent(c)) · davor \(Fmt.euro(s.salesPrev4w))" }
        return s.sales4w > 0 ? "neu" : "davor \(Fmt.euro(s.salesPrev4w))"
    }
    private var changeColor: Color {
        guard let c = s.change4w else { return .strongSecondary }
        return c >= 0 ? .green : .red
    }

    // MARK: Chart

    private var chartCard: some View {
        Card {
            CardHeader(title: "Umsatz pro Woche", symbol: "chart.xyaxis.line", color: .indigo, note: "inkl. Rückerstattungen")
            WeeklyChart(weeks: s.weeks)
                .frame(height: 200)
        }
    }
}

// MARK: - Weekly chart

struct WeeklyChart: View {
    let weeks: [WeekPoint]
    @State private var selected: Date?

    private var selectedPoint: WeekPoint? {
        guard let selected else { return nil }
        return weeks.min { abs($0.weekStart.timeIntervalSince(selected)) < abs($1.weekStart.timeIntervalSince(selected)) }
    }

    var body: some View {
        Chart {
            ForEach(weeks) { w in
                AreaMark(x: .value("Woche", w.weekStart, unit: .weekOfYear), y: .value("Umsatz", w.sales))
                    .interpolationMethod(.linear)
                    .foregroundStyle(LinearGradient(colors: [Color.accentColor.opacity(0.35), Color.accentColor.opacity(0)],
                                                    startPoint: .top, endPoint: .bottom))
                LineMark(x: .value("Woche", w.weekStart, unit: .weekOfYear), y: .value("Umsatz", w.sales))
                    .interpolationMethod(.linear)
                    .foregroundStyle(Color.accentColor)
                    .lineStyle(StrokeStyle(lineWidth: 2, lineJoin: .round))
            }
            if let p = selectedPoint {
                RuleMark(x: .value("Woche", p.weekStart, unit: .weekOfYear))
                    .foregroundStyle(Color.secondary.opacity(0.4))
                    .annotation(position: .top, overflowResolution: .init(x: .fit(to: .chart), y: .disabled)) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text("ab \(Fmt.week(p.weekStart))").font(.caption2)
                            Text("\(Fmt.euro(p.sales)) · \(p.orders) Best.").font(.caption.weight(.semibold)).monospacedDigit()
                        }
                        .padding(.horizontal, 8).padding(.vertical, 5)
                        .background(.background, in: .rect(cornerRadius: 10, style: .continuous))
                        .shadow(color: .black.opacity(0.12), radius: 6, y: 2)
                    }
            }
        }
        .chartXSelection(value: $selected)
        .chartYAxis {
            AxisMarks(position: .leading, values: .automatic(desiredCount: 4)) { v in
                AxisGridLine()
                AxisValueLabel {
                    if let d = v.as(Double.self) { Text(Fmt.euro(d, decimals: 0)) }
                }
            }
        }
        .chartXAxis {
            AxisMarks(values: .stride(by: .month, count: 2)) { _ in
                AxisValueLabel(format: .dateTime.month(.abbreviated).locale(Locale(identifier: "de_DE")))
            }
        }
        .accessibilityLabel("Umsatz pro Woche der letzten 12 Monate")
        .accessibilityValue(weeks.isEmpty ? "Keine Daten" : "Höchste Woche \(Fmt.euro(weeks.map(\.sales).max() ?? 0))")
    }
}

// MARK: - TikTok

struct TikTokCard: View {
    let snapshot: DashboardSnapshot

    var body: some View {
        Card(tint: .mint) {
            CardHeader(title: "TikTok", symbol: "music.note", color: .black, note: "12 Monate")
            Metric(label: "TikTok-Umsatz", value: Fmt.euro(snapshot.tiktokSales), large: true)
            HStack {
                Metric(label: "Bestellungen", value: Fmt.int(snapshot.tiktokOrders))
                Metric(label: "Anteil am Umsatz", value: Fmt.percent(snapshot.tiktokShare))
            }
            Text(snapshot.tiktokOrders > 0
                 ? "Gezählt werden Bestellungen über einen TikTok-Verkaufskanal und Shop-Bestellungen mit TikTok als Herkunft. Creator-Auszahlungen sind nicht enthalten."
                 : "Über Shopify kommt bisher kein TikTok-Umsatz an. Sobald TikTok Shop verbunden ist oder Käufer über TikTok-Links kommen, erscheinen die Zahlen hier. Creator-Auszahlungen sind nicht enthalten.")
                .font(.footnote)
                .foregroundStyle(Color.strongSecondary)
        }
    }
}

// MARK: - Anbindungen

struct ConnectionsCard: View {
    @Environment(DashboardStore.self) private var store

    var body: some View {
        Card {
            CardHeader(title: "Apps und Anbindungen", symbol: "square.grid.2x2.fill", color: .gray, note: "Status")
            HStack(alignment: .top, spacing: 12) {
                tile("Shopify", symbol: "bag.fill", color: .green, state: shopState)
                tile("Commslayer", symbol: "bubble.left.fill", color: .blue, state: store.hasCommslayer ? (store.snapshot.support == nil ? .error : .live) : .off)
                tile("TikTok", symbol: "music.note", color: .black, state: store.snapshot.tiktokOrders > 0 ? .live : .idle)
                tile("Facebook", symbol: "f.cursive", color: .indigo, state: facebookState)
            }
            Text("Grün: liefert Daten · Orange: verbunden, aber noch kein Umsatz · Grau: nicht eingerichtet · Rot: Fehler")
                .font(.caption)
                .foregroundStyle(Color.strongSecondary)
        }
    }

    enum ConnState {
        case live, idle, off, error
        var color: Color { switch self { case .live: .green; case .idle: .orange; case .off: .gray; case .error: .red } }
        var label: String { switch self { case .live: "liefert Daten"; case .idle: "kein Umsatz"; case .off: "nicht eingerichtet"; case .error: "Fehler" } }
        var symbol: String { switch self { case .live: "checkmark"; case .idle: "minus"; case .off: "xmark"; case .error: "exclamationmark" } }
    }

    private var shopState: ConnState {
        if store.isSample { return .off }
        if !store.hasShopify { return .off }
        return store.snapshot.weeks.isEmpty ? .error : (store.snapshot.orders12m > 0 ? .live : .idle)
    }
    private var facebookState: ConnState {
        store.snapshot.sources.contains { $0.name.localizedCaseInsensitiveContains("facebook") && $0.sales > 0 } ? .live : .idle
    }

    private func tile(_ name: String, symbol: String, color: Color, state: ConnState) -> some View {
        VStack(spacing: 8) {
            Image(systemName: symbol)
                .font(.title3.weight(.semibold))
                .foregroundStyle(.white)
                .frame(width: 52, height: 52)
                .background(color.gradient, in: .rect(cornerRadius: 15, style: .continuous))
                .overlay(alignment: .bottomTrailing) {
                    // Status shown by colour and symbol, never colour alone.
                    Image(systemName: state.symbol)
                        .font(.system(size: 8, weight: .heavy))
                        .foregroundStyle(.white)
                        .frame(width: 16, height: 16)
                        .background(state.color, in: .circle)
                        .overlay { Circle().stroke(Color(uiColor: .systemBackground), lineWidth: 2) }
                        .offset(x: 4, y: 4)
                }
            Text(name).font(.caption).lineLimit(1).minimumScaleFactor(0.8)
        }
        .frame(maxWidth: .infinity)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(name): \(state.label)")
    }
}

// MARK: - iOS 27 navigation bar minimization (gated: the target is iOS 26)

extension View {
    @ViewBuilder
    func minimizingNavigationBarOnScroll() -> some View {
        if #available(iOS 27.0, *) {
            toolbarMinimizationBehavior(.onScrollDown, for: .navigationBar)
        } else {
            self
        }
    }
}

#Preview {
    NavigationStack { OverviewScreen() }
        .environment(DashboardStore())
}
