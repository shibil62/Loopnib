# Publishing Loopnib

1. Keep the version in src/updates.py, About, desktop shortcuts, installer files and launcher/app.rc consistent. Run the full suite and build both installers using the [build guide](guide.md).
2. Check the installers on Windows 10 and 11. Try the Orbit example, a project with audio and a short MP4 export. Review [verification notes](verification.md) for coverage.
3. Commit source and screenshots. Keep binaries, private projects, signing material, runtime files and caches outside Git. Tag the tested commit with a three-part version such as v1.0.0.
4. Create a draft GitHub release in shibil62/Loopnib. Attach the x64 EXE and MSI. GitHub adds the tagged source archives. Publish as the latest stable release when ready.
5. Check https://api.github.com/repos/shibil62/Loopnib/releases/latest for the tag and assets. Open F1 in the previous build and check for updates. The new build should report that it is current. Prereleases and drafts do not trigger notifications.

For the MSI use Windows Settings to uninstall. For EXE installs close the editor, move any projects saved inside the installation folder, and remove the versioned Loopnib folder under LocalAppData / Programs and the matching Start menu shortcut. Keep the .motionforge profile folder.
