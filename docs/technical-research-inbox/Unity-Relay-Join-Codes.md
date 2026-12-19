# Unity Relay join codes
Owner-supplied research; unverified, not implemented.

## Setup
Evaluate com.unity.services.relay and com.unity.services.authentication or Unity 6 unified com.unity.services.multiplayer. Link Unity project to cloud services, configure Relay and UnityTransport protocol as required by installed package version.

## Authentication
Initialize with await UnityServices.InitializeAsync(); then await AuthenticationService.Instance.SignInAnonymouslyAsync(); before enabling host/join buttons.

## Host reference
```csharp
var hostAlloc = await RelayService.Instance.CreateAllocationAsync(3);
string roomCode = await RelayService.Instance.GetJoinCodeAsync(hostAlloc.AllocationId);
var utp = NetworkManager.Singleton.GetComponent<UnityTransport>();
utp.SetRelayServerData(new RelayServerData(hostAlloc, "dtls"));
NetworkManager.Singleton.StartHost();
```
Three joining peers plus host for four-player squad. Display join code in waiting room via TMP label; optional Copy button using GUIUtility.systemCopyBuffer.

## Client
Replace IP field with join-code input, trim and uppercase; obtain join allocation using Relay service, configure UnityTransport with new RelayServerData(clientAlloc, "dtls"), then StartClient. Investigate six-character codes, official Netcode Relay manual, Relay tutorial and UnityTransport API; WebGL wss support and older API differences.

## Review notes
- Verify actual pinned Unity/NGO/UTP/Services versions and current official API; unified Multiplayer Services may require different session APIs. Do not assume code length or legacy constructor compatibility.
- Handle initialization, authentication, allocation, join failures, cancellation, timeouts, duplicate clicks, disconnect, shutdown and allocation expiry. StartClient success is not connection confirmation.
- Prefer encrypted transport; UDP fallback is a deliberate security tradeoff, not automatic. Validate platform support.
- Verify service pricing, quotas, cloud project ownership and permissions before enabling; do not create paid resources without approval.
- Integrate existing Annex session controls and retain direct-IP local testing. Test remote networks, host departure, invalid/expired codes, full sessions and synchronized scene loading.
- No packages installed, cloud settings changed or tests performed.
