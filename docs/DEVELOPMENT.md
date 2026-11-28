# Development

Read [MASTER_CONTEXT.md](../MASTER_CONTEXT.md), then run the regression suite from the repository root.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Use an isolated home with `installer/manage.py` to test setup, checks, uninstall, and repair without registering a real LaunchAgent. Use a fresh Mac account or managed test Mac for full production-path installation and Resolve menu verification. End-to-end checks should also confirm the source project is unchanged and the imported copy has editable word layers with unchanged text, fonts and animation values.

On macOS, build the GUI application with `installer/build-app.sh <output-directory>`. The app carries only RidgewayX code and configuration. A maintainer can sign the built app with the organization's appropriate Developer ID Application identity, add the hardened runtime for notarization, submit the ZIP using Apple's notary service, staple the approved application, and rebuild the final ZIP. Assess the stapled archive on a test Mac before release. Publish SHA-256 checksums for the exact shipped bytes.

Make a new versioned release branch for compatibility work. Update MASTER_CONTEXT.md, the changelog, named version, pinned dependency inventory, checksums and verification record. Keep the v1.0.0 tag and assets immutable. Test with an authorized fixture. Keep proprietary archives, binaries, credentials, personal paths, downloaded dependencies and footage out of Git.
