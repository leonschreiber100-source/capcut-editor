import SwiftUI

/// Task sheet: Cancel on the leading edge, Save (prominent) on the trailing edge.
/// No presentationBackground and no glassEffect: the system sheet is already glass.
struct SettingsSheet: View {
    @Environment(DashboardStore.self) private var store
    @Environment(\.dismiss) private var dismiss

    @State private var shopDomain = ""
    @State private var shopifyToken = ""
    @State private var commslayerToken = ""
    @State private var loaded = false

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("deinshop.myshopify.com", text: $shopDomain)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .keyboardType(.URL)
                        .textContentType(.URL)
                    SecureField(store.hasShopify ? "Gespeichert – leer lassen zum Behalten" : "Admin-API-Token (shpat_…)", text: $shopifyToken)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                } header: {
                    Text("Shopify").foregroundStyle(Color.primary)
                } footer: {
                    Text("Shopify-Admin → Einstellungen → Apps → Apps entwickeln → eigene App mit dem Scope „read_reports“ anlegen und den Admin-API-Token hier einfügen.")
                }

                Section {
                    SecureField(store.hasCommslayer ? "Gespeichert – leer lassen zum Behalten" : "Integration Token", text: $commslayerToken)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                } header: {
                    Text("Commslayer").foregroundStyle(Color.primary)
                } footer: {
                    Text("Commslayer → Settings → Integration tokens. Das Token braucht Lese-Rechte für Reports und Konversationen und läuft nach 90 Tagen ab.")
                }

                Section {
                    Label("Die Zugangsdaten bleiben im Schlüsselbund dieses Geräts.", systemImage: "lock.fill")
                        .font(.footnote)
                }
            }
            .navigationTitle("Zugang")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Abbrechen", role: .cancel) { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Sichern") {
                        store.saveCredentials(
                            shopDomain: shopDomain,
                            shopifyToken: shopifyToken.isEmpty ? nil : shopifyToken,
                            commslayerToken: commslayerToken.isEmpty ? nil : commslayerToken
                        )
                        dismiss()
                        Task { await store.refresh() }
                    }
                    .buttonStyle(.glassProminent)
                    .disabled(shopDomain.trimmingCharacters(in: .whitespaces).isEmpty && commslayerToken.isEmpty && !store.hasCommslayer)
                }
            }
            .onAppear {
                guard !loaded else { return }
                loaded = true
                shopDomain = store.shopDomain
            }
        }
        .presentationDetents([.medium, .large])
    }
}

#Preview {
    Text("Hintergrund")
        .sheet(isPresented: .constant(true)) {
            SettingsSheet().environment(DashboardStore())
        }
}
