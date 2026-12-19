# Handheld radar and multiplayer lobby
Owner-supplied experimental research; condensed reference, not compiled or tested.

## HandheldRadarDisplay.cs
World Space Canvas 100x100, scale .0015, mounted on scanner. References playerRoot, radarScreenRect (center pivot), blipDotPrefab, sweepLineImage. maxScanRadius=22m, monsterLayer, blipDisplayDuration=3.2s.
- Update: Q calls ScanAndPlotBlips; sweep rotates -240 degrees/s; display timer decreases and blip alpha clamps timer/1s.
- ScanAndPlotBlips destroys previous dots, clears list, checks references, OverlapSphere around playerRoot, screen radius = rect.width*.45.
- For each collider: worldOffset=col.transform.position-playerRoot.position; localOffset=playerRoot.InverseTransformDirection(worldOffset); planar=(localOffset.x,localOffset.z); normalizedPos=Vector2.ClampMagnitude(planar/maxScanRadius,1); instantiate dot under screen rect, anchoredPosition=normalizedPos*screenRadius. Reset display timer.
- Review: bind to accepted authoritative scanner pulse rather than raw Q; owner-only input; deduplicate entity colliders; pool dots; explicitly clear expired blips and handle large frame delta; distinguish elevation/vent contacts and decide whether scanner reveals stationary entities. Use server-approved contact snapshots rather than relying on client colliders; avoid leaking unintended hidden entity information.

## MultiplayerLobbyUI.cs
Unity UI, TMPro, NGO, UnityTransport, SceneManagement. Fields mainMenuPanel, lobbyWaitingPanel, hostButton, joinButton, startMissionButton, ipInputField, statusText; facilitySceneName="FacilityLevel_01".
- Start unlocks/shows cursor, defaults IP to 127.0.0.1, adds button listeners and client connect/disconnect callbacks.
- Host: SetTransportAddress("0.0.0.0",7777); StartHost(); on success show lobby with host launch button and update count.
- Join: trim IP or default loopback; set address port 7777; show connecting status; StartClient(); on true show waiting panel without launch button.
- SetTransportAddress obtains UnityTransport from NetworkManager.Singleton and calls SetConnectionData(ip,port).
- UpdatePlayerCountStatus uses ConnectedClientsIds.Count; host displays count, client displays waiting for host.
- Host launch checks IsServer and calls NetworkManager.Singleton.SceneManager.LoadScene(facilitySceneName,LoadSceneMode.Single).
- OnDestroy unsubscribes connect/disconnect callbacks.
- Review: StartClient returning true means startup initiated, not connection established. Handle timeout, rejection, disconnect, retry, shutdown, duplicate clicks and scene load failure. Validate address and port; use explicit server listen address rather than treating 0.0.0.0 as client destination. Guard singleton/references, remove button listeners, validate host-only launch and readiness. Integrate existing Annex session controls instead of competing lobby architecture.

## Owner testing and deployment suggestions
- Register LobbyMenu and FacilityLevel_01 in Unity build scene list (Unity 6 Build Profiles as applicable).
- Evaluate Multiplayer Play Mode for host/client testing; retain standalone multi-process tests.
- Direct IP/LAN testing; later investigate Unity Relay join codes or Steam/Facepunch transport. Relay typically configures UnityTransport rather than replacing it; sample contains no Relay implementation. Transport changes require compatibility, authentication, session lifecycle and regression testing; unchanged gameplay code is not guaranteed.
- Test voice mimicry (consent required), ankle dragging, pipe puzzles, vent ambushes and radar.
- The collected architecture is a research library, not evidence of a functioning integrated prototype. Full scripts not archived verbatim in this commit.
