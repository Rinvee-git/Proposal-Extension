# Native theme crossfade

Animate the browser's root view-transition snapshots when an already-mounted theme provider changes its resolved palette. Fade the new snapshot over the old one using CSS opacity only. Actual forms, tables, and editor ancestors do not transform or animate. The snapshot overlay does not intercept pointer events. Login and authenticated pages share the same provider implementation.

Apply initial themes synchronously, with no entrance transition. Skip transitions for reduced motion, hidden documents, and browsers without the native API. Rapid changes skip older transitions and invalidate their pending callbacks so the newest choice wins. Cleanup prevents a transition from applying a previous account's palette after navigation/unmount. No libraries or runtime dependencies are added.

Browser API semantics were checked against [MDN startViewTransition](https://developer.mozilla.org/en-US/docs/Web/API/Document/startViewTransition) and [skipTransition](https://developer.mozilla.org/en-US/docs/Web/API/ViewTransition/skipTransition): skipping an animation still invokes its update callback, so generation checks are required.
