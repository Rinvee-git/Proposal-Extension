# Fixed role permissions and read-only workspace pages

Use the owner's simpler proposed policy rather than introducing a permission editor, per-user overrides, or database-backed role definitions. Keep the existing Admin, Reviewer, and User (author) roles. No new dependencies or schema changes are needed.

All three roles can open Projects, Templates, Jobs, and Settings. Existing ownership limits remain: Users access their own projects/jobs; Reviewers and Admins retain their existing broader review scope. Users and Reviewers can inspect active template schemas and view global AI settings, but cannot upload, modify, activate, or deactivate templates or change global AI/provider/privacy settings. Personal theme and motion preferences remain editable by everyone. User management and audit logs remain admin-only. Existing authorized per-conversion provider selection is unchanged.

Define the policy centrally in the backend and return effective permissions from authentication responses. The frontend uses these permissions for navigation and action visibility; server dependencies independently enforce the same policy. Unknown roles receive no permissions. Role changes are already administrator-only and revoke sessions. A later interactive role editor would need an explicit follow-up design, persistence, and privilege-escalation safeguards.
