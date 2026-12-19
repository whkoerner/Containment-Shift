# First-person casino — shared interaction, roulette and blackjack tables

Status: owner-supplied technical research, 2026-12-19. Inbox candidate only; no code compiled or integrated. Related: [3D Casino Prize Wheel and Weighted Rewards](3D-Casino-Prize-Wheel-and-Weighted-Rewards.md), [Casino Vehicle Rewards and Roguelike Architecture](Casino-Vehicle-Rewards-and-Roguelike-Architecture.md), [D-017 / PR #33](https://github.com/whkoerner/Containment-Shift/pull/33), P06-M02-T02.

## Original pasted research

build a complete first-person 3D casino in Unity with multiple games, use a single Raycast interaction system for the player and build each game around a shared CasinoReward architecture so they all pay out to the same vehicle and currency pool.
Here is how to set up the first-person interaction and the 3D mechanics for all four games cleanly.

1. First-Person Raycast Interaction (Walk Up & Click)

Instead of messy trigger zones, let the player look directly at levers, buttons, or betting spots and press E (or Left Click).
Attach this to your Player Camera (PlayerInteractor.cs):

```csharp
using UnityEngine;

public interface IInteractable
{
    string GetPromptText(); // e.g., "Press E to Spin ($100)"
    void Interact();
}

public class PlayerInteractor : MonoBehaviour
{
    public float interactDistance = 3f;
    public LayerMask interactLayer;

    void Update()
    {
        Ray ray = new Ray(transform.position, transform.forward);
        if (Physics.Raycast(ray, out RaycastHit hit, interactDistance, interactLayer))
        {
            if (hit.collider.TryGetComponent(out IInteractable interactable))
            {
                // Update your crosshair UI text here with interactable.GetPromptText()
                if (Input.GetKeyDown(KeyCode.E))
                {
                    interactable.Interact();
                }
            }
        }
    }
}
```

Use code with caution.
• Setup: Put every clickable 3D lever, button, or table chip on an Interactable layer and attach a script that implements IInteractable.
This response stopped early. Try again for a full response, or ask a follow-up.

First person, all the games

To build the remaining first-person casino table games (Roulette and Blackjack), use a Table Camera Lock controller paired with mouse-raycast 3D betting spots and physical card/chip prefabs so players can walk up in first person, sit down, and play directly on the 3D table.
Since you already have the Prize Wheel, Slot Machine, and PlayerInteractor from earlier, here is the complete setup for the camera transition and the C# logic for both table games.

1. First-Person Table Camera Lock (TableCameraController.cs)

Attach this to each table (Roulette and Blackjack). When the player presses E on the table, it locks movement, frees the mouse cursor, and moves the camera to look down at the felt.

```csharp
using UnityEngine;

public class TableCameraController : MonoBehaviour, IInteractable
{
    public Transform cameraSeatPoint;      // Empty object positioned above the table
    public MonoBehaviour playerMovement;   // Assign your FirstPersonController script
    public MonoBehaviour mouseLook;        // Assign your CameraLook script

    private Camera mainCam;
    private Transform originalParent;
    private Vector3 originalLocalPos;
    private Quaternion originalLocalRot;
    private bool isSeated = false;

    public string GetPromptText() => isSeated ? "" : "Press E to Sit & Play";

    public void Interact()
    {
        if (!isSeated) SitDown();
    }

    void Update()
    {
        if (isSeated && (Input.GetKeyDown(KeyCode.Escape) || Input.GetKeyDown(KeyCode.Tab)))
            StandUp();

        // Allow clicking 3D betting pads or Hit/Stand buttons while seated
        if (isSeated && Input.GetMouseButtonDown(0))
        {
            Ray ray = mainCam.ScreenPointToRay(Input.mousePosition);
            if (Physics.Raycast(ray, out RaycastHit hit, 10f))
            {
                if (hit.collider.TryGetComponent(out ITableButton btn))
                    btn.OnTableClick();
            }
        }
    }

    private void SitDown()
    {
        isSeated = true;
        mainCam = Camera.main;
        originalParent = mainCam.transform.parent;
        originalLocalPos = mainCam.transform.localPosition;
        originalLocalRot = mainCam.transform.localRotation;

        playerMovement.enabled = false;
        mouseLook.enabled = false;
        Cursor.lockState = CursorLockMode.None;
        Cursor.visible = true;

        mainCam.transform.SetParent(null);
        mainCam.transform.position = cameraSeatPoint.position;
        mainCam.transform.rotation = cameraSeatPoint.rotation;
    }

    private void StandUp()
    {
        isSeated = false;
        mainCam.transform.SetParent(originalParent);
        mainCam.transform.localPosition = originalLocalPos;
        mainCam.transform.localRotation = originalLocalRot;

        playerMovement.enabled = true;
        mouseLook.enabled = true;
        Cursor.lockState = CursorLockMode.Locked;
        Cursor.visible = false;
    }
}

public interface ITableButton { void OnTableClick(); }
```

Use code with caution.

2. 3D Roulette Table (RouletteTable.cs)

Set up clickable 3D colliders on the table layout (Red, Black, or specific numbers 0–36) that implement ITableButton and call PlaceBet().

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

public class RouletteTable : MonoBehaviour
{
    public Transform wheelMesh;
    public Transform ballPivot;          // Empty parent at wheel center; child is the ball mesh
    public float pocketRadius = 0.45f;
    public CasinoReward jackpotVehicle;  // Optional vehicle reward if hitting exact Green 0

    private int betNumber = -1;          // -1 = no number bet, 0-36 = exact number
    private string betColor = "";        // "Red" or "Black"
    private int currentBet = 0;
    private bool isSpinning = false;

    private readonly HashSet<int> redNumbers = new HashSet<int> 
    { 1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36 };

    public void PlaceColorBet(string color, int amount)
    {
        if (isSpinning || !PlayerEconomy.SpendCoins(amount)) return;
        betColor = color;
        betNumber = -1;
        currentBet += amount;
    }

    public void SpinWheel()
    {
        if (isSpinning || currentBet == 0) return;
        StartCoroutine(SpinRoutine());
    }

    private IEnumerator SpinRoutine()
    {
        isSpinning = true;
        int winningNumber = Random.Range(0, 37); // 0 to 36
        float duration = 4f;
        float elapsed = 0f;

        while (elapsed < duration)
        {
            elapsed += Time.deltaTime;
            float speed = Mathf.Lerp(720f, 0f, elapsed / duration);
            wheelMesh.Rotate(Vector3.up, speed * Time.deltaTime);
            ballPivot.Rotate(Vector3.up, -speed * 1.5f * Time.deltaTime);
            yield return null;
        }

        // Payout evaluation
        string resultColor = (winningNumber == 0) ? "Green" : (redNumbers.Contains(winningNumber) ? "Red" : "Black");

        if (winningNumber == 0 && jackpotVehicle != null)
            UnlockManager.UnlockItem(jackpotVehicle.unlockID);
        else if (betNumber == winningNumber)
            PlayerEconomy.AddCoins(currentBet * 35);
        else if (betColor == resultColor)
            PlayerEconomy.AddCoins(currentBet * 2);

        currentBet = 0;
        betColor = "";
        isSpinning = false;
    }
}
```

Use code with caution.

3. 3D Blackjack Table (BlackjackTable.cs)

Attach 3D buttons on the table edge (Deal, Hit, Stand) that call the public methods below. Cards instantiate physically onto two Transform anchors.

```csharp
using System.Collections.Generic;
using UnityEngine;

public class BlackjackTable : MonoBehaviour
{
    public GameObject cardPrefab;          // Flat quad/box mesh with card front/back
    public Transform playerHandAnchor;
    public Transform dealerHandAnchor;
    public int tableBet = 100;

    private List<int> deck = new List<int>();
    private List<int> playerHand = new List<int>();
    private List<int> dealerHand = new List<int>();
    private List<GameObject> spawnedCards = new List<GameObject>();
    private bool roundActive = false;

    public void StartRound()
    {
        if (roundActive || !PlayerEconomy.SpendCoins(tableBet)) return;

        ClearTable();
        BuildAndShuffleDeck();
        roundActive = true;

        DealCard(playerHand, playerHandAnchor);
        DealCard(dealerHand, dealerHandAnchor);
        DealCard(playerHand, playerHandAnchor);
        DealCard(dealerHand, dealerHandAnchor);
    }

    public void Hit()
    {
        if (!roundActive) return;
        DealCard(playerHand, playerHandAnchor);

        if (CalculateScore(playerHand) > 21)
            EndRound(false); // Player busts
    }

    public void Stand()
    {
        if (!roundActive) return;

        while (CalculateScore(dealerHand) < 17)
            DealCard(dealerHand, dealerHandAnchor);

        int pScore = CalculateScore(playerHand);
        int dScore = CalculateScore(dealerHand);

        if (dScore > 21 || pScore > dScore) EndRound(true);
        else if (pScore == dScore) { PlayerEconomy.AddCoins(tableBet); roundActive = false; } // Push
        else EndRound(false);
    }

    private void DealCard(List<int> hand, Transform anchor)
    {
        int cardValue = deck[0];
        deck.RemoveAt(0);
        hand.Add(cardValue);

        Vector3 offset = new Vector3(hand.Count * 0.12f, hand.Count * 0.002f, 0f);
        GameObject card = Instantiate(cardPrefab, anchor.position + offset, anchor.rotation);
        spawnedCards.Add(card);
    }

    private int CalculateScore(List<int> hand)
    {
        int total = 0, aces = 0;
        foreach (int card in hand)
        {
            if (card == 1) { aces++; total += 11; }
            else total += Mathf.Min(card, 10);
        }
        while (total > 21 && aces > 0) { total -= 10; aces--; }
        return total;
    }

    private void BuildAndShuffleDeck()
    {
        deck.Clear();
        for (int s = 0; s < 4; s++)
            for (int v = 1; v <= 13; v++) deck.Add(v);

        for (int i = 0; i < deck.Count; i++)
        {
            int rnd = Random.Range(i, deck.Count);
            (deck[i], deck[rnd]) = (deck[rnd], deck[i]);
        }
    }

    private void EndRound(bool playerWon)
    {
        roundActive = false;
        if (playerWon) PlayerEconomy.AddCoins(tableBet * 2);
    }

    private void ClearTable()
    {
        playerHand.Clear();
        dealerHand.Clear();
        foreach (var c in spawnedCards) Destroy(c);
        spawnedCards.Clear();
    }
}
```

Use code with caution.

Quick Setup Checklist for All 4 Games

• Economy & Save Hook: Make sure PlayerEconomy and UnlockManager are static classes or singletons so your Prize Wheel, Slots, Roulette, and Blackjack all add/spend from the exact same balance.
• Card Textures: On cardPrefab, pass the cardValue (1–13) into a CardVisuals script to swap the card's UV offset or material texture when instantiated.
With

## Integration and review notes (separate from original)

- Source ends with an incomplete "With". Four games are referenced but this submission provides only interaction, seating, roulette and blackjack code. Slots and horse racing still require separate designs; do not claim they are implemented.
- Reuse the existing Annex Input System, local-owner camera, session controls, and proposed common interaction contract in Vault/Architecture.md. Do not introduce a conflicting global IInteractable or a second input stack. Local camera raycasts are presentation/request mechanisms, not authority; host validates reach, obstruction, seat lease, sender, action and revision. Layer masks must not allow interaction through walls.
- Table camera: use the local player's camera, a seat-scoped input context and an explicit table control layer. Restore prior input/cursor/camera state on exit, pause, disconnect, disabled table, destroyed player or scene transition. Do not pause host simulation when sitting. Prevent multiple seats or cross-table mouse interaction. Test both local solo and remote players; keep body/collision and camera position contracts separate.
- Roulette: no number-bet method is supplied, and accumulating stakes while overwriting betColor/betNumber changes the meaning of previous wagers. Validate positive amount, allowed bet and balance, then either lock a single all-in bet or track independent immutable bet entries as appropriate to the approved design. Exact-number payout arithmetic is inconsistent with stake deduction if 35:1 net is intended (gross return 36 times stake); define and disclose rules explicitly, use checked integer arithmetic. Green 0 automatic vehicle unlock bypasses the approved vehicle purchase entitlement. Spin animation does not align ball with selected pocket; use real pocket ordering, pointer/ball placement and target orientation, and test every result. Do not infer outcomes from physics or visual animation.
- Blackjack: scoring and shuffle are useful prototype references, but card suits/visual ranks are missing, dealer hole-card visibility, natural blackjack, soft-17 rule, push and round progression require explicit rules. Keep hidden deck/outcomes on authority, validate action sequence, use one settlement transaction, handle interruption/rejoin and exhausted deck. Offsets should be table-local. Card prefabs need real rank/suit presentation and hidden back state. No additional rules or odds approved by this note.
- Shared economy: reuse #31 shift settlement and D-017 career design. ScriptableObjects are definitions; persistent integer ledger, round ID/revision, selected stake, outcome, entitlement and one-time limb retry are host/solo domain state. The prototype PlayerEconomy/UnlockManager calls are unresolved placeholders, not a tested API. No direct vehicle grants that bypass mandatory win and purchase; no real-money wagers or cash-out.
- Acceptance: engine-free seeded fixture tests of each named game, invalid bets/actions, contention, duplicate settlement, loss/decline/retry/win, interruption and reconnect; then Unity first-person seat entry/exit, cursor recovery, visual agreement and multiplayer checks. Reuse the current gameplay stack; $0 additional cost. Graybox tables, cards, levers and chips can later be replaced by Studio-approved assets. No implementation, compilation, or new dependency claimed.
