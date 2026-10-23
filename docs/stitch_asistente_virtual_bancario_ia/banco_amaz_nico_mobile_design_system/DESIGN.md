---
name: Banco Amazónico Mobile Design System
colors:
  surface: '#faf8ff'
  surface-dim: '#d2d9f4'
  surface-bright: '#faf8ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f2f3ff'
  surface-container: '#eaedff'
  surface-container-high: '#e2e7ff'
  surface-container-highest: '#dae2fd'
  on-surface: '#131b2e'
  on-surface-variant: '#444652'
  inverse-surface: '#283044'
  inverse-on-surface: '#eef0ff'
  outline: '#757684'
  outline-variant: '#c5c5d4'
  surface-tint: '#3c57b9'
  primary: '#00185e'
  on-primary: '#ffffff'
  primary-container: '#002a8f'
  on-primary-container: '#7f99ff'
  inverse-primary: '#b7c4ff'
  secondary: '#9a4600'
  on-secondary: '#ffffff'
  secondary-container: '#fd7700'
  on-secondary-container: '#5a2600'
  tertiary: '#002616'
  on-tertiary: '#ffffff'
  tertiary-container: '#003e27'
  on-tertiary-container: '#45b180'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#dde1ff'
  primary-fixed-dim: '#b7c4ff'
  on-primary-fixed: '#001452'
  on-primary-fixed-variant: '#1f3ea0'
  secondary-fixed: '#ffdbc9'
  secondary-fixed-dim: '#ffb68c'
  on-secondary-fixed: '#321200'
  on-secondary-fixed-variant: '#753400'
  tertiary-fixed: '#8df7c1'
  tertiary-fixed-dim: '#71dba6'
  on-tertiary-fixed: '#002113'
  on-tertiary-fixed-variant: '#005235'
  background: '#faf8ff'
  on-background: '#131b2e'
  surface-variant: '#dae2fd'
typography:
  headline-xl:
    fontFamily: Space Grotesk
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
    letterSpacing: -0.03em
  headline-lg:
    fontFamily: Space Grotesk
    fontSize: 26px
    fontWeight: '700'
    lineHeight: 34px
    letterSpacing: -0.02em
  headline-md:
    fontFamily: Space Grotesk
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Space Grotesk
    fontSize: 18px
    fontWeight: '600'
    lineHeight: 24px
  body-lg:
    fontFamily: Hanken Grotesk
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-md:
    fontFamily: Hanken Grotesk
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  body-sm:
    fontFamily: Hanken Grotesk
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
  financial-amount-hero:
    fontFamily: Space Grotesk
    fontSize: 36px
    fontWeight: '700'
    lineHeight: 44px
    letterSpacing: -0.02em
  financial-amount-card:
    fontFamily: Space Grotesk
    fontSize: 22px
    fontWeight: '700'
    lineHeight: 28px
  telemetry-code:
    fontFamily: JetBrains Mono
    fontSize: 11px
    fontWeight: '500'
    lineHeight: 14px
    letterSpacing: 0.04em
  label-md:
    fontFamily: Hanken Grotesk
    fontSize: 13px
    fontWeight: '600'
    lineHeight: 18px
    letterSpacing: 0.01em
  label-sm:
    fontFamily: Hanken Grotesk
    fontSize: 11px
    fontWeight: '600'
    lineHeight: 14px
    letterSpacing: 0.02em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  gutter: 1rem
  gutter-sm: 0.75rem
  margin: 1rem
  margin-tablet: 1.5rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2rem
---

## Brand & Style

This design system establishes a high-trust, mission-critical mobile banking experience rooted in South American financial UX standards—combining the rock-solid institutional dependability of top Peruvian commercial banks with cutting-edge real-time AI assistance and visible security engineering.

### Brand Personality & Emotional Targets
- **Inviolable Trust & Institutional Solvency:** Conveying zero-failure confidence, bank-grade encryption, and regulatory rigor through deep chromatic anchoring.
- **Dynamic Promptness:** Highlighting instant transactions (e.g., transfers via mobile rails like Yape/PLIN equivalents), instant token generation, and sub-second AI query resolution.
- **Cognitive Clarity:** Dense financial data (balances in Peruvian Soles `S/` and US Dollars `US$`) rendered legible under bright daylight and high-stress scenarios.
- **Active Transparency:** Exposing technical telemetry (session safety, token lifespans, automated PII scrubbing via Presidio) as visible UX signals to build consumer confidence.

### Design Movement
- **Corporate Modern with Tactile Precision:** A crisp, high-density layout paradigm relying on layered flat surfaces, deep navy blue structural framing, vivid interactive orange accents, subtle hairline dividers, and controlled ambient depth. Micro-interactions convey tactile physical feedback (haptic spring, deliberate card elevation) during financial operations.

## Colors

The palette balances institutional stability with high-visibility interaction cues. The base canvas relies on high-luminance, neutral slate tones to keep balances readable and eliminate glare.

### Strategic Color Roles
- **Primary Navy (`#002A8F`):** Anchors primary navigation bars, master balance card surfaces, active state headers, and core action containers. Signifies stability and legal fidelity.
- **Secondary Orange (`#FF7800`):** Reserved exclusively for high-intent conversion points: primary financial CTAs ("Transferir", "Pagar"), promotional accelerators, live AI conversational highlights, and unread security notifications.
- **Tertiary Success Emerald (`#00875A`):** Applied to incoming credits, approved biometrics, cryptographic verification validation chips, and sub-millisecond latency markers.
- **Neutral Dark (`#0F172A`):** The primary typographic ink, providing an ultra-high 13.8:1 contrast ratio against white cards for strict WCAG AAA readability.
- **Slate Tonal Bases:**
  - Canvas / Screen Ground: `#F4F6FA` (cool, anti-glare operational surface)
  - Card / Panel Surface: `#FFFFFF`
  - Subtle Dividing Rule: `#E2E8F0`
- **Security Telemetry Palette:**
  - PII Masking Shield: `#0284C7` (Sky Blue)
  - Biometric / Active TOTP countdown: `#7C3AED` (Deep Violet)
  - Critical Auth Expiry / Revocation: `#DC2626` (Crimson)

## Typography

The typographic hierarchy utilizes three specialized typefaces to cleanly partition financial authority, general communication, and technical security data.

### Typographic Allocations
- **Display & Large Numerics (`Space Grotesk`):** Engineered for balance overviews, transaction amounts, and section headers. Features geometric discipline with high character differentiation. When rendering financial balances (`S/ 14,250.80` or `US$ 3,120.00`), the font is forced into `font-variant-numeric: tabular-nums` to guarantee vertical decimal alignment across multi-account views.
- **Interface & Operational Reading (`Hanken Grotesk`):** Contemporary grotesque built for hyper-legibility on high-DPI OLED mobile screens. Used across transaction narrative feeds, transfer recipient lists, AI response dialogues, and card metadata.
- **Security Telemetry & Monospace (`JetBrains Mono`):** Dedicated to technical indicators including masked PAN accounts (`•••• 9842`), CCI account identifiers, TOTP verification tokens, JWT validity countdowns, and Microsoft Presidio redaction chips (`[DNI MASKED]`).

## Layout & Spacing

The layout is built around an uncompromising 4px/8px baseline grid designed primarily for ergonomic, single-handed mobile navigation (thumb-zone ergonomics).

### Grid Structure & Adaptation
- **Mobile Handheld (360px - 428px):** A single-column primary canvas with a fixed `16px` (`margin`) outer edge boundary. Quick-action rails (e.g., "Transferir", "Pagar Servicios", "Efectivo Móvil") use horizontal snap carousels with `gutter-sm` (12px) separation.
- **Tablet / Large Form Factor (429px - 834px):** Adapts into a 6-to-8 column fluid layout with `margin-tablet` (24px) borders, allowing the primary balance/security telemetry card to anchor on the left while transactional streams and AI conversational panels sit adjacent.

### Vertical Rhythm
- Maintain tight grouping inside operational components (`space-xs` and `space-sm` for account labels and balance pairings).
- Separate discrete functional blocks (Cards stack, Quick-Actions, Recent Ledger) using `space-lg` to create unmistakable visual boundaries without excessive whitespace.

## Elevation & Depth

Visual hierarchy uses restrained, ambient depth inspired by physical payment cards and high-spec financial hardware, avoiding flat ambiguity and muddy Neomorphic shadows.

### Elevation Hierarchy
- **Base Level 0 (Canvas):** Solid `#F4F6FA`. Non-interactive backdrop.
- **Level 1 (Structural Cards & Modules):** Pure `#FFFFFF` fill with an ultra-fine structural outline: `border: 1px solid rgba(15, 23, 42, 0.06)`. Subtle ambient grounding shadow: `box-shadow: 0 2px 4px -1px rgba(0, 42, 143, 0.04), 0 4px 12px -2px rgba(15, 23, 42, 0.03)`.
- **Level 2 (Active Interactive Cards & Modals):** Primary navy account cards and floating action drawers: `box-shadow: 0 8px 24px -4px rgba(0, 42, 143, 0.16), 0 2px 6px -1px rgba(0, 0, 0, 0.04)`.
- **Level 3 (AI Assistant Drawer & Biometric Sheets):** Bottom sheets and modal verification layers: `box-shadow: 0 -8px 32px 0 rgba(15, 23, 42, 0.20)`. Surfaces utilize a translucent scrim backdrop (`rgba(15, 23, 42, 0.65)`) with an inline blur filter (`backdrop-filter: blur(8px)`).
- **Interactive Depress Feedback:** On tap, actionable cards downscale slightly to `scale(0.985)` with shadow collapse, signaling tactile commitment before balance alteration.

## Shapes

The design system employs a disciplined **Rounded (Level 2)** geometry across all core structures, softening enterprise banking into an approachable everyday utility while maintaining professional order.

### Radius Implementations
- **Standard UI Elements (`0.5rem` / 8px):** Badges, input text fields, security telemetry pills, and table line-item selections.
- **Interactive Containers (`1rem` / 16px):** Primary credit/debit digital cards, transaction history cards, transfer confirmation dialogs, and AI assistant prompt bubbles.
- **Sheet Shells & Overlays (`1.5rem` / 24px):** Applied to the top corners of sliding biometric bottom sheets, TOTP key entry sheets, and full-screen drawer presentations.
- **Pill Targets (`9999px`):** Used exclusively for system-state chips (e.g., `2FA ACTIVO`, `LATENCY 38ms`) and secondary icon touch points.

## Components

### Buttons & Action Bars
- **Primary CTA ("Transferir / Pagar"):** Rich orange fill (`#FF7800`), bold white label (`#FFFFFF`), `height: 52px`, `border-radius: 12px`. High-contrast drop shadow: `0 4px 14px rgba(255, 120, 0, 0.35)`.
- **Secondary Navy Action:** Deep corporate navy outline or subtle fill (`#002A8F` with 8% alpha), navy typography.
- **Security Confirmation Button:** Incorporates a continuous progress ring inside the button to indicate active session signature generation.

### Telemetry Badges & Security Indicators
- **Presidio PII Masking Chip:** Pill-shaped badge featuring a subtle shield icon, monospaced text (`[PII_FILTERED]`), background `rgba(2, 132, 199, 0.08)`, border `1px solid rgba(2, 132, 199, 0.25)`, text `#0284C7`.
- **Auth & Latency Benchmark Badge:** Compact container displaying server handshake speeds: `● 28ms | TLS 1.3 | JWT OK`, set in `JetBrains Mono` 11px, text `#00875A`.

### Biometric & TOTP Verification Components
- **Biometric Prompt Matrix:** Bottom sheet containing an active Lottie fingerprint/FaceID pulse frame. Pulsing boundary rings transition from Primary Navy (`#002A8F`) to Success Emerald (`#00875A`) upon biometric consensus.
- **TOTP Clave Dinámica Cell:** A 6-digit segmented input with automatic focus hopping. Features an integrated radial countdown timer (30-second window) indicating real-time OTP validity.

### Financial Account & Multi-Currency Cards
- **Dual Currency Selector:** Prominent segmented toggle between Peruvian Soles (`S/`) and US Dollars (`US$`). Smooth sliding background indicator.
- **Account Card:** Deep navy gradient surface (`linear-gradient(135deg, #002A8F 0%, #001B5E 100%)`). Text rendered in high-contrast crisp white. Displays account type, masked account number (`CCI`), clear tabular currency amount, and a quick-action "Ocultar Saldo" eye icon.

### Modern AI Financial Assistant Interface
- **Contextual Copilot FAB / Pull-up:** Positioned on the lower right thumb-zone. Features a dynamic micro-badge indicating streaming AI readiness.
- **AI Conversation Cells:** Incoming assistant responses sit on an ultra-light slate surface (`#EEF2F6`) with a 2px left border in vibrant orange (`#FF7800`). Financial values extracted in responses are automatically parsed into actionable inline micro-cards ("Pagar recibo de Luz detectado: S/ 142.50").

### Input Fields & Transaction Selectors
- **Currency Entry Field:** Minimal border with a dominant, oversized Space Grotesk denomination indicator (`S/`). Numeric input relies on custom high-contrast in-app numeric keypads to eliminate mobile keyboard layout drift.
- **Error States:** Border changes to `#DC2626` accompanied by an inline status label and haptic error feedback.