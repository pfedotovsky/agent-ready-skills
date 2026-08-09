# Repository evidence policy

Use evidence in this order:

1. commands executed successfully in the current repository;
2. CI workflows and repository-owned task runners;
3. maintained manifests and their scripts;
4. current maintainer documentation;
5. framework conventions as candidates to test, never as proof.

When two sources disagree, run the narrowest safe command or ask the user if
the choice changes the development workflow. Preserve the conflict in the final
report; do not silently choose the more convenient source.

A command is verified only when it ran in the correct working directory during
the current onboarding task. Missing dependencies, unavailable services, and
credentials are boundaries to report, not reasons to claim success.
