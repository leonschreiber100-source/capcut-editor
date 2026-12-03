import SwiftUI

@main
struct GlyveraApp: App {
    @State private var store = DashboardStore()

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(store)
                .task { await store.refresh() }
        }
    }
}

/// App shell. Functional layer: the system tab bar (glass), its bottom accessory (glass),
/// and the navigation bars with their toolbar items (glass). Everything else is content.
struct RootView: View {
    @Environment(DashboardStore.self) private var store

    var body: some View {
        TabView {
            Tab("Übersicht", systemImage: "square.grid.2x2.fill") {
                NavigationStack { OverviewScreen() }
            }
            Tab("Verkauf", systemImage: "cart.fill") {
                NavigationStack { SalesScreen() }
            }
            Tab("Service", systemImage: "bubble.left.and.text.bubble.right.fill") {
                NavigationStack { ServiceScreen() }
            }
            .badge(store.snapshot.support?.openTickets ?? 0)
        }
        .tabBarMinimizeBehavior(.onScrollDown)
        .tabViewBottomAccessory {
            StatusAccessory()
        }
    }
}

/// The bottom accessory is already glass, so only plain content and controls go inside.
private struct StatusAccessory: View {
    @Environment(DashboardStore.self) private var store
    @Environment(\.tabViewBottomAccessoryPlacement) private var placement

    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: store.isSample ? "info.circle.fill" : (store.errors.isEmpty ? "checkmark.circle.fill" : "exclamationmark.triangle.fill"))
                .foregroundStyle(store.isSample ? Color.accentColor : (store.errors.isEmpty ? Color.green : Color.orange))
                .accessibilityHidden(true)

            Text(statusText)
                .font(.callout.weight(.semibold))
                .lineLimit(1)

            Spacer()

            if store.isLoading {
                ProgressView()
                    .accessibilityLabel("Lädt")
            } else {
                Button("Aktualisieren", systemImage: "arrow.clockwise") {
                    Task { await store.refresh() }
                }
                .labelStyle(.iconOnly)
                .font(.title3)
                .frame(minWidth: 44, minHeight: 44)
            }
        }
        .padding(.horizontal, 14)
    }

    private var statusText: String {
        if store.isSample { return placement == .expanded ? "Beispieldaten – Zugang in den Einstellungen" : "Beispieldaten" }
        guard let t = store.lastUpdated else { return "Noch nicht geladen" }
        let time = t.formatted(.dateTime.hour().minute().locale(Locale(identifier: "de_DE")))
        if !store.errors.isEmpty { return "Teilweise geladen · \(time)" }
        return placement == .expanded ? "Live · aktualisiert \(time)" : "Live · \(time)"
    }
}

/// Toolbar button that opens the settings sheet (system glass toolbar item).
struct SettingsToolbar: ToolbarContent {
    @Binding var showSettings: Bool

    var body: some ToolbarContent {
        ToolbarItem(placement: .topBarTrailing) {
            Button("Einstellungen", systemImage: "gearshape") { showSettings = true }
        }
    }
}

#Preview {
    RootView().environment(DashboardStore())
}
