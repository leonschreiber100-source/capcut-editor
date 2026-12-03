import SwiftUI

// Content layer only: backdrop, cards, rows. None of these use glass.
// Glass lives in the system chrome (tab bar, toolbars, bottom accessory, sheets).

// MARK: - Formatting

enum Fmt {
    static func euro(_ v: Double, decimals: Int = 2) -> String {
        v.formatted(.currency(code: "EUR").precision(.fractionLength(decimals)).locale(Locale(identifier: "de_DE")))
    }
    static func int(_ v: Int) -> String { v.formatted(.number.locale(Locale(identifier: "de_DE"))) }
    static func percent(_ v: Double) -> String {
        v.formatted(.percent.precision(.fractionLength(1)).locale(Locale(identifier: "de_DE")))
    }
    static func signedPercent(_ v: Double) -> String { (v > 0 ? "+" : "") + percent(v) }
    static func week(_ d: Date) -> String {
        d.formatted(.dateTime.day().month(.twoDigits).year().locale(Locale(identifier: "de_DE")))
    }
    static func duration(_ seconds: Double) -> String {
        guard seconds > 0 else { return "–" }
        return Duration.seconds(seconds).formatted(.units(allowed: [.days, .hours, .minutes], width: .abbreviated, maximumUnitCount: 2))
    }
}

// MARK: - Backdrop

/// Soft blue and mint light behind everything, so the system glass has colour to refract.
struct GlyveraBackdrop: View {
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        ZStack {
            (scheme == .dark ? Color(red: 0.06, green: 0.08, blue: 0.10) : Color(red: 0.95, green: 0.96, blue: 0.98))
            Circle().fill(Color.blue.opacity(scheme == .dark ? 0.35 : 0.28))
                .frame(width: 360, height: 360).blur(radius: 110).offset(x: -140, y: -300)
            Circle().fill(Color.mint.opacity(scheme == .dark ? 0.28 : 0.30))
                .frame(width: 320, height: 320).blur(radius: 100).offset(x: 160, y: -120)
            Circle().fill(Color.indigo.opacity(scheme == .dark ? 0.25 : 0.16))
                .frame(width: 300, height: 300).blur(radius: 100).offset(x: -80, y: 320)
        }
        .ignoresSafeArea()
        .accessibilityHidden(true)
    }
}

// MARK: - Card

struct Card<Content: View>: View {
    var tint: Color? = nil
    @ViewBuilder var content: Content

    var body: some View {
        VStack(alignment: .leading, spacing: 14) { content }
            .padding(18)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background {
                RoundedRectangle(cornerRadius: 26, style: .continuous)
                    .fill(.regularMaterial)
                    .overlay {
                        if let tint {
                            RoundedRectangle(cornerRadius: 26, style: .continuous)
                                .fill(LinearGradient(colors: [.clear, tint.opacity(0.22)], startPoint: .top, endPoint: .bottom))
                        }
                    }
            }
            .containerShape(.rect(cornerRadius: 26, style: .continuous))
    }
}

/// Card header: coloured symbol tile, title, and a quiet note on the right.
struct CardHeader: View {
    let title: String
    let symbol: String
    let color: Color
    var note: String? = nil

    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: symbol)
                .font(.footnote.weight(.semibold))
                .foregroundStyle(.white)
                .frame(width: 28, height: 28)
                .background(color.gradient, in: .rect(cornerRadius: 9, style: .continuous))
                .accessibilityHidden(true)
            Text(title).font(.headline)
            Spacer(minLength: 8)
            if let note {
                Text(note).font(.caption).foregroundStyle(Color.strongSecondary)
            }
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isHeader)
    }
}

/// One number with its label.
struct Metric: View {
    let label: String
    let value: String
    var detail: String? = nil
    var detailColor: Color = .strongSecondary
    var large = false

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(label).font(.caption).foregroundStyle(Color.strongSecondary)
            Text(value)
                .font(large ? .system(.largeTitle, design: .rounded, weight: .light) : .system(.title2, design: .rounded, weight: .regular))
                .monospacedDigit()
                .lineLimit(1)
                .minimumScaleFactor(0.6)
            if let detail {
                Text(detail).font(.caption.weight(.medium)).foregroundStyle(detailColor)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .combine)
    }
}

/// A row in a card list: dot, title + subtitle, value pill.
struct ValueRow: View {
    let title: String
    let subtitle: String
    let value: String
    var dot: Color = .secondary
    var fraction: Double? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 10) {
                Circle().fill(dot).frame(width: 8, height: 8).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text(title).font(.subheadline.weight(.medium)).lineLimit(1)
                    Text(subtitle).font(.caption).foregroundStyle(Color.strongSecondary)
                }
                Spacer(minLength: 8)
                Text(value)
                    .font(.caption.weight(.semibold))
                    .monospacedDigit()
                    .padding(.horizontal, 10).padding(.vertical, 5)
                    .background(dot.opacity(0.16), in: .capsule)    // a fill, not glass
            }
            if let fraction {
                GeometryReader { geo in
                    Capsule().fill(dot.opacity(0.85))
                        .frame(width: max(4, geo.size.width * min(max(fraction, 0), 1)))
                }
                .frame(height: 4)
                .accessibilityHidden(true)
            }
        }
        .padding(.vertical, 4)
        .accessibilityElement(children: .combine)
    }
}

extension Color {
    /// Secondary text that keeps ≥ 4.5 : 1 on the light and dark cards (system .secondary measured lower).
    static let strongSecondary = Color(uiColor: UIColor { trait in
        trait.userInterfaceStyle == .dark ? UIColor(white: 1, alpha: 0.78) : UIColor(white: 0, alpha: 0.68)
    })

    static let seriesPalette: [Color] = [.blue, .mint, .indigo, .orange, .pink, .teal]
}
