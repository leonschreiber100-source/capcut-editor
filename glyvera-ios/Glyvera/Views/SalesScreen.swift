import SwiftUI

/// Verkauf: Umsatz nach Herkunft und nach Verkaufskanal. Content cards only;
/// the navigation bar and its toolbar items are the system glass.
struct SalesScreen: View {
    @Environment(DashboardStore.self) private var store
    @State private var showSettings = false

    private var s: DashboardSnapshot { store.snapshot }

    var body: some View {
        ZStack {
            GlyveraBackdrop()
            ScrollView {
                VStack(spacing: 16) {
                    Card {
                        CardHeader(title: "Umsatz nach Herkunft", symbol: "globe", color: .purple, note: "12 Monate")
                        rows(s.sources.sorted { $0.sales > $1.sales }.map { ($0.displayName, $0.orders, $0.sales) })
                    }
                    Card {
                        CardHeader(title: "Verkaufskanäle", symbol: "storefront.fill", color: .green, note: "12 Monate")
                        rows(s.channels.sorted { $0.sales > $1.sales }.map { ($0.name, $0.orders, $0.sales) })
                    }
                    if store.isSample {
                        Text("Beispieldaten: Herkunft und Kanäle der letzten 90 Tage, Stand 3. Dezember 2026.")
                            .font(.footnote)
                            .foregroundStyle(Color.strongSecondary)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                }
                .padding(.horizontal)
                .padding(.vertical, 8)
            }
            .scrollIndicators(.hidden)
            .refreshable { await store.refresh() }
        }
        .navigationTitle("Verkauf")
        .minimizingNavigationBarOnScroll()
        .toolbar { SettingsToolbar(showSettings: $showSettings) }
        .sheet(isPresented: $showSettings) { SettingsSheet() }
    }

    @ViewBuilder
    private func rows(_ items: [(String, Int, Double)]) -> some View {
        if items.isEmpty {
            Text("Noch keine Umsätze.").font(.subheadline).foregroundStyle(Color.strongSecondary)
        } else {
            let maxSales = items.map { abs($0.2) }.max() ?? 1
            VStack(spacing: 6) {
                ForEach(Array(items.enumerated()), id: \.offset) { i, item in
                    ValueRow(
                        title: item.0,
                        subtitle: item.1 == 1 ? "1 Bestellung" : "\(Fmt.int(item.1)) Bestellungen",
                        value: Fmt.euro(item.2),
                        dot: Color.seriesPalette[i % Color.seriesPalette.count],
                        fraction: maxSales > 0 ? abs(item.2) / maxSales : 0
                    )
                    if i < items.count - 1 { Divider() }
                }
            }
        }
    }
}

#Preview {
    NavigationStack { SalesScreen() }
        .environment(DashboardStore())
}
