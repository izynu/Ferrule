"""Deterministic engine. No vendor SDKs, no network on import.

Modules:
  contrast   colour math (WCAG 2.2, APCA, OKLab)
  intent     the .ferrule/intent.yaml contract
  discovery  design-system scanning
  rules      verification rules, keyed by gate id
  browser    optional rendered-page inspection
  route      visual direction ranking
  proof      design proof passports
"""
