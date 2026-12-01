# Frontend verification

## Local preview

The Living AI Workspace opens at `/agents` after sign-in. For this review,
React ran at http://127.0.0.1:5181 and proxied authentication and workspace
metadata to Django on port 8144 with an isolated PostgreSQL database. The
isolated environment stays available for the running preview. The workflow
itself uses the local mock adapter and makes no external API requests.

- Select **Restart demo** to run the Flutter example. Research and Database
  share a parallel branch. Project and Employee Matching then run after their
  prerequisites. Expand a **Demo response** to inspect the fixture result.
- To exercise approvals, submit **Save a project after approval**. The
  approval and rejection outcomes both leave records untouched.
- Submit **Simulate a research failure** to exercise error display.

## Verification results

| Check | Result |
| --- | --- |
| Frontend tests | 16 passed, including event validation, concurrency ordering, approval decisions, cancellation, failure, durations, and the four bundled character rigs |
| Oxlint | Passed with pre-existing warnings outside the new workspace |
| Production build | Passed with existing stylesheet and main bundle size warnings |
| Git whitespace check | Passed |
| Browser | Verified authenticated navigation in both directions, Office rendering, agent inspection, camera zoom/pan/reset, full-screen, efficient mode, reduced motion, keyboard resizing, light/dark themes, parallel workflow, both approval decisions, failure rendering, and cancellation |
| Responsive | 1440-pixel desktop, 768-pixel tablet and 390-pixel mobile; no page-wide horizontal overflow at tablet/mobile widths |

A browser round trip initially exposed a React root cleanup error on navigation.
Office labels now use a shared DOM overlay instead of separate renderer-managed
React roots. The post-fix navigation round trip and office tests reported no
console errors in the clean test tab.

The production build emitted separate office and scene JavaScript chunks
totaling about 109 kB before compression. The four character files total 3.19 MB.
The scene uses demand rendering when idle and caps its pixel ratio. No
hardware-level frame rate benchmark was conducted.

## Screenshots

![Desktop with completed Flutter demonstration](living-workspace-desktop.jpg)

![Mobile in dark mode](living-workspace-mobile.jpg)

The reference image mentioned in the brief was not included with the text
attachment. The workspace follows the written design requirements. See the
[office asset notes and animation limitations](02_LIVING_AI_OFFICE.md).
