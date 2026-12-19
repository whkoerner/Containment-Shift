# Modular extraction, inventory and bulkhead
Owner-supplied experimental research; condensed reference, not compiled or tested.

## NetworkBulkheadDoor.cs
NetworkBehaviour with doorMesh, openLocalOffset (0,3.2,0), slideSpeed 2.5, optional requiredPipeTank, requiresKeycard, doorAudio, hydraulicMoveClip. NetworkVariable<bool> isOpen=false. Awake caches closed local position. Server Update opens when tank fluidFillLevel >= .99; all peers MoveTowards mesh to open/closed local position. SetDoorOpenServerRpc(bool open), RequireOwnership=false, changes state and calls PlayDoorSoundClientRpc for hydraulic one-shot.
Review: requiresKeycard is unused; unrestricted RPC bypasses locks. Use existing authoritative door interaction and validated system/keycard/switch conditions. Separate lock state from open state, synchronize collision and movement, handle obstruction and late join. Prevent automatic pipe opening from overriding extraction sealing.

## MultiplayerInventory.cs and ObjectiveItem
NetworkBehaviour with playerCamera, handHoldPoint, pickupRange 2.6, itemLayer, maxSlots 3; private List<NetworkObject> _carriedItems and active slot. Owner Update: F raycast pickup, G drop active with forward * 2.5 impulse, scroll cycles slot. PickupItemServerRpc(NetworkObjectReference) checks parent null, adds item, sets Rigidbody kinematic, parents to hand, resets local pose, notifies HorrorAIDirector.Instance?.AddLootTension(item.itemValue). DropItemServerRpc(int slotIndex, Vector3 tossForce) removes, unparents, restores physics and applies impulse. SwitchActiveSlotServerRpc(int newSlot) toggles GameObject active by slot. DropAllOnDeathServer loops backwards dropping with Random.insideUnitSphere * 3 + Vector3.up * 2. ObjectiveItem has itemName="Containment Sample", itemValue=50.
Review: private list is not replicated to owner clients; server must validate capacity, sender, alive state, distance, LOS, item reservation and impulse. Use NGO network parenting or existing grab/inventory contract, not arbitrary hand transform parenting. Do not deactivate network roots to hide items. Clamp active slot after drop, handle despawn/disconnect and death atomically. Deduplicate loot tension; earlier director reference lacks Instance singleton. Use server methods internally rather than RPC wrappers. Preserve existing input bindings.

## ExtractionZoneController.cs
NetworkBehaviour on trigger inside generic extraction pod/elevator/airlock/safe room. requiredItemValue=150 (0 for system-only), optional requiredSystemPipe, extractionDoor, reviveSpawnPoint. NetworkVariable<int> currentDepositedValue=0; HashSet<ObjectiveItem> items and HashSet<MultiplayerPlayerRagdoll> players. Server OnTriggerEnter adds unique item value; resolves ragdoll in parent, tracks player and immediately revives dead player at reviveSpawnPoint. OnTriggerExit removes item value/player. AttemptExtractionServerRpc(RequireOwnership=false) checks quota AND optional pipe fill >= .99, closes door, broadcasts TriggerRoundWinClientRpc (logs only).
Review: multi-collider objects need contact counts or authoritative overlap reconciliation; resolve item parent and exclude held items as intended. Validate lever requester and zone presence, actual mission objective state, living/extracted squad policy, revive eligibility and safe spawn. Use idempotent round state machine and server-controlled transition, not client log. Handle door closure completion, late join, disconnect, duplicate events and destroyed items. AND logic supports either objective alone via configuration, but not arbitrary OR combinations; use composable objective predicates. Cosmetic fill is not quantitative pressure.

## Owner creative directions
- Containment breach / repair crew: route fluid through broken pipes while mutated test subject stalks vents.
- Bio-sample retrieval: collect glowing specimen canisters and recover downed teammates at quarantine elevator.
- Submarine / deep bunker escape: scavenge fuel cells and pressurize ballast pipes before director peak.
- Keep extraction theme-agnostic: pod, elevator, submarine airlock or safe room.

## Integration
Coordinate with existing Containment Shift door, grab, coolant, mission and session contracts. Test multiplayer authority, contested pickups, drop on death, multi-collider triggers, revive, objective combinations, extraction sealing and round transition. No production implementation or tests performed. Full scripts are not archived verbatim in this commit.
