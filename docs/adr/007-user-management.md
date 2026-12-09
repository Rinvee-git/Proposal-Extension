# Administrator-managed accounts

Use the existing users table and admin/reviewer/author permissions. Display author as User. New institutional Google accounts receive User access; later sign-ins preserve roles explicitly assigned by an administrator. Google claims and HRMIS data never grant administrative access.

Reserve rbetonio@southernleytestateu.edu.ph as the protected owner administrator. Restore its admin role at startup if it already exists; a verified, eligible first Google sign-in can create it as admin. Never create an account from an unverified identity. The owner cannot be disabled or demoted through the API. Administrators cannot disable or demote themselves.

Account creation and password resets are admin-only, with Argon2 hashing and existing concurrency limits. There is no public password registration. Existing institutional Google eligibility checks continue to apply. Disabling accounts, changing roles, or resetting passwords invalidates existing sessions. Accounts are disabled instead of deleted so research and audit history remain intact. Mutations are audited without storing passwords in the audit log. No new dependencies, tables, or services are needed.
