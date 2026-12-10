"""Ferrule: universal design intelligence for AI coding agents.

The package is layered:
  ferrule.engine      deterministic analysis, no I/O assumptions
  ferrule.adapters    host-specific install and instruction generation
  ferrule.integrations optional protocol servers (MCP)

Nothing in this package imports a vendor SDK, calls the network on import, or
requires a model provider. The CLI and MCP server are both thin front ends over
the same engine.
"""

__version__ = "1.1.0"
__all__ = ["__version__"]
