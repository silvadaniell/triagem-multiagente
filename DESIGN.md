---
version: alpha
name: TriagemIA — Sistema Multiagente de Triagem Clínica
description: Design tokens for the clinical multi-agent triage demonstration interface based on the Manchester Triage System.
colors:
  primary: "#1D4ED8"
  primary-soft: "#EFF6FF"
  primary-border: "#BFDBFE"
  emergency: "#DC2626"
  emergency-soft: "#FEF2F2"
  very-urgent: "#EA580C"
  very-urgent-soft: "#FFF7ED"
  urgent: "#CA8A04"
  urgent-soft: "#FEFCE8"
  low-urgent: "#16A34A"
  low-urgent-soft: "#F0FDF4"
  conflict: "#B45309"
  conflict-soft: "#FFFBEB"
  conflict-border: "#FDE68A"
  surface: "#FFFFFF"
  background: "#F8FAFC"
  surface-muted: "#F1F5F9"
  border-subtle: "#E2E8F0"
  border-strong: "#CBD5E1"
  on-surface: "#0F172A"
  on-surface-secondary: "#475569"
  on-surface-muted: "#64748B"
typography:
  headline-lg:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: 700
    lineHeight: 1.25
  card-title:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: 600
    lineHeight: 1.4
  body-sm:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.5
  label-xs:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: 600
    lineHeight: 1.33
rounded:
  sm: 8px
  md: 12px
  lg: 16px
  full: 9999px
spacing:
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
---

# TriagemIA — Sistema Multiagente de Triagem Clínica

## Overview
A calm, high-contrast clinical triage interface designed for a 10-minute live graduate AI demonstration. It displays all four paradigms side by side (Rule-Based, Bayesian Network, Protocol-Grounded LLM, and Neuro-Symbolic), highlights inter-agent conflicts explicitly, and runs live ablation experiments.

## Colors
- **Manchester Risk Levels**: Red (`#DC2626`) for `EMERGENCIA`, Orange (`#EA580C`) for `MUITO_URGENTE`, Yellow/Amber (`#CA8A04`) for `URGENTE`, Green (`#16A34A`) for `POUCO_URGENTE`.
- **Conflict Banner**: Warm amber (`#FFFBEB` / `#B45309`) clearly calling out agent disagreements and the governing conflict-resolution policy.
- **Surfaces**: Crisp white (`#FFFFFF`) cards over `#F8FAFC` slate canvas with `#E2E8F0` borders.

## Typography
Inter throughout, with monospace badges for rule IDs (`R01`), protocol codes (`MAN-01`), and posterior probability tables.

## Layout
- Sticky `64px` clinical top header with navigation tabs (`Demo de Casos`, `Caso Customizado`, `Teste de Ablação`).
- Clean 12-column workspace: left case selector sidebar (`4 cols`) + right multi-agent execution & conflict resolution panel (`8 cols`) with a 2×2 grid of the four agent paradigm cards.

## Elevation & Depth
Flat tonal layers with `1px` `#E2E8F0` borders and `0px 1px 2px rgba(15, 23, 42, 0.05)` card elevation.

## Shapes
`16px` cards, `12px` buttons/inputs, `8px` rule trace items, full-pill risk badges.

## Components
- **RiskBadge**: Color-coded Manchester priority pill.
- **ConflictResolutionCard**: Explicit visual highlight showing disagreeing agents and the exact clinical resolution policy triggered.
- **AgentParadigmCard**: Specialized explanation panel for each of the 4 agents (rule trace, posterior probability bars, protocol citations, neuro-symbolic extraction + inference trace).
- **AblationMatrix**: Interactive 5-configuration comparison table (Full vs. removing each agent).

## Do's and Don'ts
- **Do** use authentic Manchester triage color coding strictly for risk priority badges.
- **Don't** hide agent disagreements; surface conflicts prominently for live demo inspection.
