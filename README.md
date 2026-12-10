# affected-checks-for-unity

> **Work in progress.** Not released yet.

Run only the Unity tests a change can reach: through scripts, scenes, prefabs and data files.

```
affected-checks list --since origin/main     # which test classes, and why
affected-checks run  --since origin/main     # run them
```

When it cannot tell what depends on a file, it runs every test.

affected-checks-for-unity is not sponsored by or affiliated with Unity Technologies or its affiliates. "Unity" is a
trademark or registered trademark of Unity Technologies or its affiliates in the U.S. and elsewhere.
