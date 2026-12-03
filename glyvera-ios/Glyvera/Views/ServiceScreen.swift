import SwiftUI

/// Service: Commslayer-Tickets und Mitarbeiter (Menschen und KI-Agenten).
/// Content cards only; the navigation bar and toolbar items are the system glass.
struct ServiceScreen: View {
    @Environment(DashboardStore.self) private var store
    @State private var showSettings = false

    var body: some View {
        ZStack {
            GlyveraBackdrop()
            ScrollView {
                VStack(spacing: 16) {
                    ticketsCard
                    agentsCard
                }
                .padding(.horizontal)
                .padding(.vertical, 8)
            }
            .scrollIndicators(.hidden)
            .refreshable { await store.refresh() }
        }
        .navigationTitle("Service")
        .minimizingNavigationBarOnScroll()
        .toolbar { SettingsToolbar(showSettings: $showSettings) }
        .sheet(isPresented: $showSettings) { SettingsSheet() }
    }

    // MARK: Tickets

    @ViewBuilder
    private var ticketsCard: some View {
        Card(tint: .orange) {
            CardHeader(title: "Kundenservice", symbol: "bubble.left.and.text.bubble.right.fill", color: .orange, note: "Commslayer")
            if let sup = store.snapshot.support {
                Grid(alignment: .leading, horizontalSpacing: 16, verticalSpacing: 16) {
                    GridRow {
                        Metric(label: "Offene Tickets",
                               value: sup.openTickets.map { Fmt.int($0) + (sup.openTicketsCapped ? "+" : "") } ?? "–",
                               detail: "jetzt", large: true)
                        Metric(label: "Erstantwort (Median)", value: Fmt.duration(sup.firstResponseSeconds), detail: "30 Tage")
                    }
                    GridRow {
                        Metric(label: "Neue Tickets", value: Fmt.int(sup.createdTickets30d), detail: "30 Tage")
                        Metric(label: "Gelöst", value: Fmt.int(sup.closedTickets30d), detail: "30 Tage")
                    }
                }
            } else {
                Text(store.hasCommslayer ? "Die Ticketzahlen konnten nicht geladen werden." : "Commslayer ist noch nicht verbunden.")
                    .font(.subheadline)
                    .foregroundStyle(Color.strongSecondary)
            }
        }
    }

    // MARK: Agents

    private var agentsCard: some View {
        let agents = store.snapshot.agents
        let ai = agents.filter(\.isAI)
        let people = agents.filter { !$0.isAI }

        return Card(tint: .purple) {
            CardHeader(title: "Digitale Mitarbeiter", symbol: "sparkles", color: .purple, note: "30 Tage")

            if ai.isEmpty {
                Label("Kein KI-Agent hat in den letzten 30 Tagen Tickets bearbeitet.", systemImage: "moon.zzz.fill")
                    .font(.subheadline)
            } else {
                list(ai, symbol: "sparkles")
            }

            Text("Team").font(.subheadline.weight(.semibold)).padding(.top, 4)
            if people.isEmpty {
                Text("Keine Agents gefunden.").font(.subheadline).foregroundStyle(Color.strongSecondary)
            } else {
                list(people, symbol: "person.fill")
            }
        }
    }

    private func list(_ agents: [AgentRow], symbol: String) -> some View {
        VStack(spacing: 6) {
            ForEach(agents) { a in
                ValueRow(
                    title: a.name,
                    subtitle: "\(Fmt.int(a.ticketsReplied)) beantwortet" + (a.avgCSAT > 0 ? " · CSAT \(a.avgCSAT.formatted(.number.precision(.fractionLength(1))))" : ""),
                    value: "\(Fmt.int(a.closedTickets)) gelöst",
                    dot: a.isAI ? .purple : .blue
                )
                if a.id != agents.last?.id { Divider() }
            }
        }
    }
}

#Preview {
    NavigationStack { ServiceScreen() }
        .environment(DashboardStore())
}
