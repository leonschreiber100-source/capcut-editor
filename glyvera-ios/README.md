# Glyvera – iPhone-App

Native iOS-App (SwiftUI, Liquid Glass) mit dem Glyvera Business Overview:
Shopify-Umsatz, TikTok, Herkunft und Verkaufskanäle, Kundenservice und Agents aus Commslayer.

## Bauen

Voraussetzungen: Mac mit **Xcode 27** (iOS-27-SDK), Ziel **iOS 26.0+**.

```bash
brew install xcodegen
cd glyvera-ios
xcodegen generate
open Glyvera.xcodeproj
```

In Xcode unter *Signing & Capabilities* dein Team wählen und auf dem iPhone starten.

## Zugang einrichten (in der App: Zahnrad → Zugang)

**Shopify**
1. Shopify-Admin → Einstellungen → Apps und Vertriebskanäle → Apps entwickeln → App erstellen.
2. Admin-API-Scope **`read_reports`** aktivieren, App installieren, Admin-API-Token (`shpat_…`) kopieren.
3. In der App Shop-Domain (`708icr-mw.myshopify.com`) und Token eintragen.

**Commslayer**
1. Commslayer → Settings → Integration tokens → Create new token (Lese-Rechte für Reports und Konversationen).
2. Token in der App eintragen. Er läuft nach 90 Tagen ab.

Die Zugangsdaten liegen nur im Schlüsselbund des Geräts. Ohne Zugang zeigt die App
Beispieldaten (Glyvera, Stand 03.12.2026) und kennzeichnet sie so.

## Woher die Zahlen kommen

| Bereich | Quelle |
|---|---|
| Umsatz, Bestellungen, Wochenverlauf | Shopify `shopifyqlQuery`: `FROM sales … TIMESERIES week SINCE -365d` |
| Herkunft / Kanäle | Shopify, `GROUP BY order_referrer_source, order_referrer_name` bzw. `sales_channel` |
| TikTok | TikTok-Verkaufskanal + Bestellungen mit TikTok als Herkunft (Creator-Auszahlungen nicht enthalten) |
| Tickets (30 Tage) | Commslayer `GET /reports/overview` |
| Offene Tickets | Commslayer `GET /conversations?filter[status]=open` (gezählt, max. 1.000) |
| Agents | Commslayer `GET /reports/agents` |

## Liquid Glass

- Glas nur in der Funktionsebene: System-Tab-Bar (minimiert beim Scrollen), Bottom-Accessory
  mit Live-Status, Navigationsleisten mit Toolbar-Buttons, Einstellungs-Sheet.
- Inhalte (Karten, Diagramm, Listen) nutzen `.regularMaterial` und Füllflächen – kein Glas auf Inhalt, kein Glas auf Glas.
- iOS-27-APIs (`toolbarMinimizationBehavior`) sind mit `#available` abgesichert.
- Akzentfarbe `#0066CC` für ausreichenden Kontrast auf `.glassProminent`.
