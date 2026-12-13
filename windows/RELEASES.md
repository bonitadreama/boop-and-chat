# Boop & Chat • How to ship the next idea

Use one GitHub repository and one versioned release history for the Windows app and its supported board software. Keep every earlier download and checksum available. Mark experimental releases as pre-releases.

## Which kind of change is it?

| Idea | How to deliver it | What the builder does |
| --- | --- | --- |
| Better gallery search or setup help | Windows app release | Close the old app, extract the new one, and open it. No flash if the device protocol is unchanged. |
| New ability available to ChatGPT | Release the Windows app with the new tool and permission wording | Refresh the private plugin catalog and check the tools before enabling. Update the board only if the capability needs new firmware. |
| New touch gesture, sensor support or a face drawn in device code | Release the Windows app with its matching firmware | Read the compatibility notes first. Use Update with the last verified backup. |
| A theme or sound collection | Future optional pack, once a loader exists | Import from a local file. No arbitrary code should run on import. |

Current face designs and bell tones live in firmware. There is no loadable pack format yet. Start with a small, versioned format for data such as colors and drawing coordinates. Include a preview, size limits, compatibility checks and Remove. Never let a pack change credentials, introduce a chat tool or turn on automatic reactions.

## A release checklist

1. Track ideas in Issues. Make a branch for the change and a pull request for review. Test the old and new combinations.
2. State the tested board, Windows version, firmware compatibility and whether a plugin refresh is needed. Show how to return to the previous version. Explain any change to saved notes.
3. Build a clean template. Test an offline install, paired upgrade, wrong pairing, failed reads, rollback and gallery continuity. A simulated board cannot verify real power cycles or USB audio.
4. Ship a numbered ZIP with checksums, source, notices and a short changelog. Include only reviewed files. Never upload personal builds, pairing files, logs, saved notes, keys, flash backups or entire development folders.
5. Repeat setup from a fresh download on an independent PC and spare board before recommending it as stable. Ask testers to share only redacted findings.

## Release note template

- What changed
- Who can use it
- Windows update required?
- Board update required?
- Refresh ChatGPT tools?
- Backup and rollback steps
- Tests completed and known limitations

