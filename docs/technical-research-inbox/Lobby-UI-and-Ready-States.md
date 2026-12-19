# Lobby UI and synchronized readiness
Owner-supplied experimental research; condensed, uncompiled and untested.

## LobbyUIController.cs
MonoBehaviour referencing CoopSessionManager, mainMenuPanel, waitingRoomPanel, host/join buttons, TMP joinCodeInput, joinCodeDisplayText, copyCodeButton, copyFeedbackText, readyToggle, startGameButton.
- Start shows main menu, hides waiting room, registers button/toggle listeners.
- Host/join handlers disable both buttons, invoke session manager async-void methods, poll currentJoinCode using Task.Yield until nonempty, then enter waiting room.
- Waiting room shows join code; host-only start button initially disabled.
- Copy uses GUIUtility.systemCopyBuffer and displays Copied!
- Ready toggle calls LobbyReadyManager.Instance.SetLocalPlayerReady.
- Start calls StartFacilityMatch("Facility_Level_01").

## LobbyReadyManager.cs
NGO NetworkBehaviour singleton with TMP playerListText and startGameButton. PlayerLobbyState struct implements INetworkSerializable and IEquatable, fields ulong ClientId and bool IsReady; serializes both. NetworkList<PlayerLobbyState> playerStates.
- OnNetworkSpawn subscribes to list changes; server subscribes to connection/disconnection callbacks and registers local host ID. Refresh UI.
- Connection adds unready player; disconnection removes matching entry.
- SubmitReadyStateServerRpc(bool, ServerRpcParams), RequireOwnership=false, uses actual sender ID to update only their entry.
- Refresh builds Engineer #ClientId+1 rows with READY/NOT READY labels and green/red colors. Host button enabled when nonempty roster is entirely ready.
- StartFacilityMatch checks IsServer then calls NGO SceneManager.LoadScene(sceneName, Single).

## Setup
Register LobbyScene and Facility_Level_01 in Unity 6 Build Profiles. Candidate TMP input limit six alphanumeric characters; verify actual session code format. Referenced hierarchy SVG was not supplied.

## Review notes
- Replace async-void session methods and unbounded Task.Yield polling with awaitable results, explicit readiness, cancellation, timeout and error handling. Clear stale codes and restore buttons on failure; distinguish session creation from NGO connection readiness.
- Server must revalidate all-ready, eligible roster, phase and allowed scene at launch, not rely on disabled UI. Handle join/disconnect during launch, duplicate launch and scene load failure.
- Register existing connected clients idempotently; avoid duplicate host entries and dedicated-server pseudo-player. Unsubscribe named callbacks and dispose NetworkList according to NGO lifecycle; clear singleton on destruction.
- UI readiness should not depend on playerListText being assigned. Bind toggle and roster to authoritative state, handle late join and reset between sessions. Use accessible labels beyond color.
- Integrate existing Annex session controls and unified Multiplayer Services research; avoid duplicate lobby managers. Verify pinned SDK APIs, code length, scene naming and lifecycle.
- Test invalid codes, failures, reconnect, simultaneous readiness, late join, host departure, dedicated server and synchronized scene transition.
- Full scripts not archived verbatim; interfaces, behavior and setup preserved. No production changes or tests.
