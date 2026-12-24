"""
DHAAGA Privacy-Aware AI Security Gateway.

EXPLAIN (for Q&A):
  Every request that could reach an outside AI goes through gateway.run(). Nothing else may import the
  Gemini transport (a test enforces this). The gateway decides ALLOW, SANITISE, BLOCK or HUMAN_REVIEW
  using fixed rules from config/security_policy.json; a small local model (SLM) only advises and can
  make a decision stricter, never looser. If anything is uncertain, nothing leaves the device.
"""
