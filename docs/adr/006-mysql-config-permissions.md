# ADR 006: load MySQL configuration reliably on Docker Desktop

Accepted 2026-12-09. Observed while running the two-container MySQL 8.4 validation deployment: MySQL warns that the bind-mounted low-memory.cnf is world-writable and ignores it. Windows bind-mount permissions cannot establish the trusted POSIX mode MySQL requires.

Mount the supplied configuration read-only outside MySQL's include directory. A minimal shell entrypoint copies it to /etc/mysql/conf.d/low-memory.cnf, sets mode 0644, then execs the official image's entrypoint with mysqld. The official entrypoint retains its initialization and privilege-drop behavior. Verify actual variables after startup; successful Compose validation alone cannot prove the configuration loaded.

This uses the existing app/db deployment and official MySQL image. No runtime package, service, database driver or additional container is added. The wrapper fails startup if copying or setting permissions fails rather than silently running with unintended defaults.
