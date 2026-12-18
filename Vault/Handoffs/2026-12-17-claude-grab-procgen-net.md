---
title: Claude handoff - grabbables, procedural join, walkable facility
date: 2026-12-17
author: Claude
tasks: P01-M03-T07, P01-M03-T08, P01-M03-T09, ProcGen priorities 3-4
---

# Handoff: networked grabbables, procedural multiplayer join, walkable facility

Read [[CurrentStatus]] for the latest PASS / FAIL / NOT RUN table. This note explains the design and how to continue.

## Grabbables (P01-M03-T07..T09) - [PR #12](https://github.com/whkoerner/Containment-Shift/pull/12), branch `claude/annex-grab`

Stacked on the door ([PR #9](https://github.com/whkoerner/Containment-Shift/pull/9)). Everything is under `Assets/ContainmentShift/Grab/`; no shared file (Annex scene, player prefab, motor, session UI) was edited.

- **Authority.** The host owns the Rigidbody (NetworkTransform in server mode + NetworkRigidbody: clients are kinematic and interpolate) and a holder lease (`Rules/GrabModel.cs`, engine-free). Peers send revisioned grab, release and throw requests. While holding, the holder streams only a look direction (unreliable, 20 Hz). The host derives the hold point from its own copy of the holder's player, and the throw velocity from aim, carry velocity and mass. A client can never set position, velocity or impulse.
- **Rules.** One holder per object, one object per player; explicit rejections (AlreadyHeld, AlreadyHolder, HoldingOther, StaleRevision, TooSoon, OutOfRange, Obstructed, TooHeavy over 25 kg, NotEligible, NotHolder, InvalidAim) are sent back to the requester. Requests reaching the host in the same frame are arbitrated lowest client id first. Release on: request, throw, disconnect (callback or player object gone), leash (object stuck more than 2.5 m from its hold point for 0.75 s). A new session resets ownership and the authored pose.
- **Physics.** Held objects are driven by a bounded velocity toward the hold point (speed falls with mass, gravity off, continuous collision), so they still collide with walls; collisions with the holder's own colliders are ignored while held. Throws are bounded (12 m/s); dropped objects return to gravity and wake.
- **Input.** `NetworkedGrabUser` (one per scene, local only): E grab/drop, F or LMB throw, prompt and rejection text. Same cursor-lock rule as the door user.
- **Test scene.** `Annex_GrabTest.unity` (built by `GrabTestSceneBuilder`): six props 2-40 kg, obstruction pillar, 1.2 m passage, drop-target bin, eye-height pedestal crate.
- **Validation.** `tools/validation/run_grab_validation.py` + `.github/workflows/grab-validation.yml` run separate player processes: 2 and 4 players, contested rounds, 100 cycles, SIGKILL while holding + rejoin, late join, input path under Xvfb, simulated moderate / 5% loss / 500 ms stall.
- **Known limits.** Host wins contested grabs under latency (arrival order); a crashed holder is released after the transport timeout (~30 s; a clean disconnect is immediate); no client-side anticipation of the held object (the holder sees it about one RTT late); heavy objects are refused, not co-carried; host trusts the holder's owner-driven position (TD-001).
- **Next.** Hand smoothing for the holder; cooperative carry (two bounded force contributions, never two owners); shorter disconnect timeout for crashed holders; Windows run with two humans.

## Procedural multiplayer join (priority 3) - [PR #13](https://github.com/whkoerner/Containment-Shift/pull/13), branch `claude/procgen-netsync`

Stacked on [PR #11](https://github.com/whkoerner/Containment-Shift/pull/11). Implements the D-011 contract that was previously only written down.

- `Core/ManifestSync.cs` (engine-free): `FacilityTicket` = generator version, catalog version and hash, archetype, seed, manifest hash and size. Client logic: refuse an incompatible catalog or unknown archetype; regenerate when the generator version matches and compare hash and length; otherwise fetch. A fetched manifest must pass size cap (256 KiB; largest of 600 sampled is 15.7 KB), hash and length, parse, header-vs-ticket, local catalog and the independent layout validator before anything is built. `ManifestAssembler` bounds chunk index, size and total and requires valid UTF-8.
- `Net/ProcGenSessionSync.cs` (NGO): host generates, validates, builds and publishes the ticket (host-written NetworkVariable). Clients regenerate or request the manifest (rate-limited, one retry for transit damage), build from the validated layout, and report verdict plus a geometry digest; the host logs whether each client's geometry matches its own.
- Generator output is unchanged (`pg-0.1.0`, golden hashes untouched).
- **Not done.** Dynamic objects inside a generated facility (doors, props, hazards stay host-owned NetworkObjects; not yet placed into generated rooms); mid-session regeneration; Windows.

## Walkable facility (priority 4) - branch `claude/procgen-walkable`

- Finding: the overview "ramp" stair is a single 45-degree ramp under a full slab; not walkable when floors are stacked.
- Added a switchback stairwell style (two 32-degree flights with a landing, an opening only above the upper flight, lanes mirrored so doors avoid the blocked parts) and `ProcGenWalkTest`: Unity-physics standing spots (raycasts + player capsule), step-limited links, spawn clearance, reachability of extraction / objectives / rooms, and a real CharacterController walk to extraction. Results in [[CurrentStatus]].

## Interaction backbone (priority 2) - analysis only, nothing changed

Door and grab users duplicate the same local pieces: find the local player camera, respect the cursor-lock rule, raycast, show a prompt, read E, send a host-validated request. Proposed smallest shared contract (for Sol to approve before anyone edits the door):

```csharp
public interface IInteractable            // implemented by NetworkedDoor, NetworkedGrabbable, later valves/switches
{
    string Prompt { get; }                 // "open door", "grab toolbox (8 kg)"
    bool IsAvailable { get; }              // locally known, cosmetic only; the host still validates
    float MaxDistance { get; }
    void Interact();                       // sends the revisioned request; never changes state locally
}
```

One `LocalInteractor` would own targeting, cursor rule, prompt, E key and rejection feedback; the host-side validation (range to nearest collider, line of sight ignoring players, revision, cooldown) could move into a shared static helper. Grab keeps its extra verbs (throw) on its own input. Do this only after both components have their Windows runs, so the validated behaviour is the baseline.
