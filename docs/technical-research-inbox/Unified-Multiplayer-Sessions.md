# Unified Unity multiplayer sessions
Owner-supplied experimental research; unverified against installed packages, uncompiled and untested.

## Setup
Link Unity Cloud project, configure Authentication/Lobby/Relay as applicable, evaluate com.unity.services.multiplayer and com.unity.netcode.gameobjects. Configure UnityTransport according to pinned SDK documentation.

## CoopSessionManager.cs
```csharp
using System.Threading.Tasks;
using Unity.Services.Authentication;
using Unity.Services.Core;
using Unity.Services.Multiplayer;
using UnityEngine;

public class CoopSessionManager : MonoBehaviour
{
    public int maxPlayers = 4;
    public string currentJoinCode;
    private ISession activeSession;

    async void Start()
    {
        await UnityServices.InitializeAsync();
        if (!AuthenticationService.Instance.IsSignedIn)
            await AuthenticationService.Instance.SignInAnonymouslyAsync();
        Debug.Log($"Signed in! Player ID: {AuthenticationService.Instance.PlayerId}");
    }

    public async void HostCoopSession()
    {
        var options = new SessionOptions
        {
            MaxPlayers = maxPlayers,
            IsPrivate = false
        }.WithRelayNetwork();
        activeSession = await MultiplayerService.Instance.CreateSessionAsync(options);
        currentJoinCode = activeSession.Code;
        Debug.Log($"Lobby Hosted! Share this Join Code with friends: {currentJoinCode}");
    }

    public async void JoinCoopSessionByCode(string joinCode)
    {
        if (string.IsNullOrWhiteSpace(joinCode)) return;
        activeSession = await MultiplayerService.Instance.JoinSessionByCodeAsync(joinCode.Trim().ToUpper());
        currentJoinCode = activeSession.Code;
        Debug.Log($"Successfully joined friend's lobby: {currentJoinCode}");
    }

    public async void QuickJoinPublicSession()
    {
        var quickJoinOptions = new QuickJoinOptions { CreateSession = true };
        var sessionOptions = new SessionOptions { MaxPlayers = maxPlayers }.WithRelayNetwork();
        activeSession = await MultiplayerService.Instance.MatchmakeSessionAsync(quickJoinOptions, sessionOptions);
        currentJoinCode = activeSession.Code;
    }

    public async void LeaveSession()
    {
        if (activeSession != null)
        {
            await activeSession.LeaveAsync();
            activeSession = null;
        }
    }
}
```

## Optional Steam integration and testing
Evaluate Facepunch.Steamworks for overlays, friends and rich presence carrying session join codes; alternative community NGO Facepunch transport using Steam networking. Evaluate Multiplayer Play Mode (com.unity.multiplayer.playmode) for up to four local editor players, alongside standalone and remote network tests.

## Review notes
- Verify current SDK API, session privacy semantics, transport setup, deprecation claims, pricing and quotas against official documentation before implementation. No free-tier guarantee.
- Integrate existing Annex session controls and earlier Relay research; avoid duplicate NetworkManager startup or competing session managers.
- Gate buttons on authentication readiness; handle async exceptions, cancellation, concurrent requests, disconnects, session expiry, host departure and cleanup. Clear join code on leave; use invariant casing. Avoid logging player IDs and join codes in production.
- Prefer private friend sessions by default if approved; public matchmaking is a separate opt-in feature. Validate compatibility and scene readiness before mission launch.
- Steam integration requires platform setup and compatibility verification; do not assume transport replacement is transparent or free in all circumstances.
- Test invalid/full/expired codes, multiple local identities, remote connection, leave/rejoin and synchronized gameplay. No cloud resources created, packages installed or production changes made. Source logic preserved with comments condensed.
