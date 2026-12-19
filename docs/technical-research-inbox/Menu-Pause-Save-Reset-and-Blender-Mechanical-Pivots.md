# Main menu, pause/reset confirmation and Blender mechanical pivot walkthrough

Status: owner-supplied technical research, 2026-12-19. Inbox candidate only; not compiled, imported or integrated. Related: [Unified JSON Save, Reactive HUD and Feedback](Unified-JSON-Save-Reactive-HUD-and-Feedback.md), [First-Person Casino Roulette and Blackjack](First-Person-Casino-Roulette-and-Blackjack.md), [Emote Wheel, Wardrobe and Crate Radar](Emote-Wheel-Wardrobe-and-Crate-Radar.md), [Rare Cosmetic Crates, Outfits and First-Person Emotes](Rare-Cosmetic-Crates-Outfits-and-First-Person-Emotes.md), [Blender Mechanical Pivots and FBX](Blender-Mechanical-Pivots-and-FBX.md), [Pause Mic Calibration and Tower Pressure Board](Pause-Mic-Calibration-and-Tower-Pressure-Board.md), [D-017 / PR #33](https://github.com/whkoerner/Containment-Shift/pull/33).

## Original pasted research

Since we already wrote the core MainMenuController and PauseMenuController scripts and the high-level Blender checklist two turns ago, let's build directly on those by giving you the exact step-by-step Unity Canvas hierarchy/wiring setup (including a Confirmation Modal for Save Reset and an Input Lock guard so Esc doesn't collide with TableCameraController or EmoteWheelUI), followed by a concrete Blender step-by-step build walkthrough for a moving-part tool, casino wheel, and crate lid.

1. Main Menu & Pause Menu UI: Canvas Setup & Save Reset Confirmation

To prevent players from accidentally wiping their savegame.json and to stop Esc from clashing with your casino tables or emotes, use this upgraded MenuUIController.cs and Canvas layout.

A. Unified Menu & Pause Script (MenuUIController.cs)

This replaces the earlier split scripts with one clean controller that handles Main Menu, In-Game Pause, Audio Mixer/Listener Volume, and a 2-Step Save Reset Confirmation:

```csharp
using System.IO;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

public class MenuUIController : MonoBehaviour
{
    [Header("Mode")]
    public bool isMainMenuScene = false;
    public string hubSceneName = "CasinoHub";
    public string mainMenuSceneName = "MainMenu";

    [Header("Main Menu Buttons")]
    public Button continueButton;
    public GameObject resetConfirmModal;   // Popup panel: "Are you sure? Yes / No"

    [Header("Pause Menu Panels")]
    public GameObject pausePanel;
    public MonoBehaviour firstPersonLook;  // Assign camera look script (leave empty on MainMenu)

    [Header("Audio")]
    public Slider volumeSlider;

    private bool isPaused = false;
    private string SavePath => Path.Combine(Application.persistentDataPath, "savegame.json");

    void Start()
    {
        Time.timeScale = 1f;
        if (resetConfirmModal != null) resetConfirmModal.SetActive(false);

        // Load saved volume
        float savedVol = PlayerPrefs.GetFloat("MasterVolume", 1f);
        AudioListener.volume = savedVol;
        if (volumeSlider != null)
        {
            volumeSlider.value = savedVol;
            volumeSlider.onValueChanged.AddListener(OnVolumeChanged);
        }

        if (isMainMenuScene)
        {
            Cursor.lockState = CursorLockMode.None;
            Cursor.visible = true;
            RefreshContinueButton();
        }
        else if (pausePanel != null)
        {
            pausePanel.SetActive(false);
        }
    }

    void Update()
    {
        if (isMainMenuScene) return;

        // Use P or Esc to pause—only if cursor is currently locked (not seated at a casino table or drafting)
        if (Input.GetKeyDown(KeyCode.P) || (Input.GetKeyDown(KeyCode.Escape) && Cursor.lockState == CursorLockMode.Locked))
        {
            if (isPaused) ResumeGame();
            else PauseGame();
        }
        else if (isPaused && Input.GetKeyDown(KeyCode.Escape))
        {
            ResumeGame();
        }
    }

    // --- Main Menu Actions ---
    public void OnContinueClicked()
    {
        SaveSystem.Load();
        SceneManager.LoadScene(hubSceneName);
    }

    public void OnNewGameClicked()
    {
        // If a save exists, ask before wiping; otherwise start fresh immediately
        if (File.Exists(SavePath) && resetConfirmModal != null)
            resetConfirmModal.SetActive(true);
        else
            ConfirmResetAndStart();
    }

    public void ConfirmResetAndStart()
    {
        SaveSystem.ResetSave();
        if (resetConfirmModal != null) resetConfirmModal.SetActive(false);

        if (isMainMenuScene)
            SceneManager.LoadScene(hubSceneName);
        else
            RefreshContinueButton();
    }

    public void CancelReset()
    {
        if (resetConfirmModal != null) resetConfirmModal.SetActive(false);
    }

    // --- Pause Menu Actions ---
    public void PauseGame()
    {
        isPaused = true;
        pausePanel.SetActive(true);
        Time.timeScale = 0f;
        if (firstPersonLook != null) firstPersonLook.enabled = false;
        Cursor.lockState = CursorLockMode.None;
        Cursor.visible = true;
    }

    public void ResumeGame()
    {
        isPaused = false;
        if (resetConfirmModal != null) resetConfirmModal.SetActive(false);
        pausePanel.SetActive(false);
        Time.timeScale = 1f;
        if (firstPersonLook != null) firstPersonLook.enabled = true;
        Cursor.lockState = CursorLockMode.Locked;
        Cursor.visible = false;
    }

    public void ReturnToMainMenu()
    {
        Time.timeScale = 1f;
        SceneManager.LoadScene(mainMenuSceneName);
    }

    public void QuitGame() => Application.Quit();

    private void OnVolumeChanged(float val)
    {
        AudioListener.volume = val;
        PlayerPrefs.SetFloat("MasterVolume", val);
    }

    private void RefreshContinueButton()
    {
        if (continueButton != null)
            continueButton.interactable = File.Exists(SavePath);
    }
}
```

Use code with caution.

B. Unity Hierarchy & Button Wiring

1. Create Canvas: Right-click Hierarchy -> UI > Canvas. Set Canvas Scaler to Scale With Screen Size (1920 x 1080).
2. Main Menu Scene (isMainMenuScene = true):
    • Add buttons: Btn_Continue (OnContinueClicked), Btn_NewGame (OnNewGameClicked), Btn_Quit (QuitGame), and Slider_Volume.
    • Add a child panel Panel_ResetConfirm with Btn_Yes (ConfirmResetAndStart) and Btn_No (CancelReset).
3. Gameplay Scenes (isMainMenuScene = false):
    • Put Panel_Pause inside your HUD Canvas with Btn_Resume (ResumeGame), Slider_Volume, Btn_ResetSave (opens Panel_ResetConfirm), and Btn_MainMenu (ReturnToMainMenu).
    • Note on TableCameraController: Because MenuUIController checks Cursor.lockState == CursorLockMode.Locked before pausing on Esc, pressing Esc while seated at Blackjack/Roulette cleanly stands you up first without accidentally opening the pause menu.

2. Step-by-Step Blender Workflow for Your 3 Assets

Instead of generic theory, follow these exact Blender keystrokes for your Crate Lid, Casino Prize Wheel, and Moving/Disconnecting Tool so their pivots and axes match your Unity scripts right out of the box.

A. Hinged Cosmetic Crate Lid (CosmeticLootCrate.cs)

Our script rotates the lid on its local X-axis (Quaternion.Euler(-110f, 0f, 0f)):
1. Model the crate base and lid as two separate objects (Crate_Base and Crate_Lid).
2. Orient the crate so its front faces -Y in Blender (which becomes +Z forward in Unity).
3. Select Crate_Lid, press Tab (Edit Mode), and select the back bottom edge where the hinge sits.
4. Press Shift + S -> Cursor to Selected.
5. Press Tab (Object Mode), right-click Crate_Lid -> Set Origin > Origin to 3D Cursor.
6. Press Ctrl + A -> Rotation & Scale (never apply Location after setting a custom pivot, or the origin will snap back to 0,0,0!).

B. Casino Prize Wheel (CasinoMachine / RouletteTable)

1. Model the wheel cylinder lying flat or upright, facing -Y in Blender.
2. In Edit Mode, select the center vertex/ring of the wheel axle -> Shift + S -> Cursor to Selected.
3. In Object Mode, right-click -> Set Origin > Origin to 3D Cursor, then Ctrl + A -> Rotation & Scale.
4. Slice Alignment: Make sure Slice 0 starts directly at the top (12 o'clock under your pointer flapper) so index 0 in your prizePool list matches the visual slice under the pointer at 0° rotation.

C. Moving & Disconnecting Tool (CrateRadarTool / ToolController)

1. Separate Meshes: Split the Tool Body, Spinning Dish, Signal Needle, and Detachable Battery into four separate objects (P -> Selection).
2. Set Individual Pivots:
    • Tool Body: Put origin at the grip center (this aligns with your player's HandSocket).
    • Spinning Dish & Needle: Snap 3D cursor to the center pin of each part -> Set Origin > Origin to 3D Cursor.
    • Detachable Battery: Put origin at its center of mass so Rigidbody physics tumbles naturally when ejected.
3. Export Two .fbx Files:
    • File 1 (Tool_Radar.fbx): Select the Body, Dish, and Needle -> File > Export > FBX. Check Selected Objects, set Apply Scalings to FBX Units Scale, and export.
    • File 2 (Tool_Battery.fbx): Select only the Battery, move it to world (0,0,0) (Alt + G), Ctrl + A -> Rotation & Scale, and export as its own prefab for detachablePartPrefab.
If

## Integration and review notes (separate from supplied source)

- Source ends with incomplete "If". References to earlier menu scripts do not establish that those scripts are present or working in the live project. Preserve the supplied controller, Canvas wiring and Blender steps as research; no implementation, compile or import claimed.
- Critical multiplayer pause defect: PauseGame sets Time.timeScale to zero, freezing the host's simulation during a live NGO session. Reuse the existing Annex session/pause controls, Input System and local-owner movement gating. Only offline solo may pause simulation through an explicit pause service. Separate menu visibility from simulation state. Restore prior state rather than unconditionally setting timeScale to 1 and reenabling look.
- Cursor lock is a presentation state, not an input ownership guard. TableCameraController and MenuUIController can see the same Esc press in different Update order: the table may restore the cursor before the menu evaluates it. P bypasses the cursor guard entirely. Define a central input context stack or dispatcher with exactly one consumer per action: confirmation modal, menu, casino seat, emote wheel/playback, vehicle, upgrade draft, gameplay. Explicitly cancel/exit the top context before considering pause. Disable movement, tool use and interaction as appropriate, not only look. Handle focus loss, scene changes, death, disconnect and controller/keyboard navigation. Do not replace proven session controls wholesale without reproducing a blocker and coordinating ownership.
- Save reset must fail closed if confirmation UI is missing. The sample immediately calls ConfirmResetAndStart when an existing save has no assigned modal, defeating confirmation. Validate modal and profile identity, require an explicit affirmative action, block background clicks, allow cancellation, and never expose destructive profile reset to ordinary remote clients or an active shared career. Prefer create-new-profile or reversible archive/backup to destructive overwrite. Use the existing versioned atomic save/recovery design; verify reset/load success before scene transition or success UI. Do not infer a valid save from File.Exists. Prevent stale static state, pending casino transactions, old unlocks or duplicate callbacks from contaminating a reset. Refresh HUD and profile state. Define allowed reset scope and preserve settings separately. Test missing modal, No/Yes, double click, corrupt save, disk failure and interrupted reset.
- Main menu transitions must use existing NGO session lifecycle for connected games: cleanly disconnect/shutdown or return the authorized host/crew through the agreed scene flow; direct SceneManager.LoadScene is not sufficient for synchronized gameplay. Continue should restore a valid career/run and pending settlement rather than always assume CasinoHub exists. Scene names are proposed placeholders. Register and validate scene references and Canvas/EventSystem bindings in the actual Unity project. Keep volume a nonauthoritative local preference, clamp values, avoid duplicate slider listeners and remove subscriptions on teardown; AudioListener.volume is master gain, not an AudioMixer implementation. Add accessible modal focus and UI scaling tests.
- Blender pivots: the supplied manual workflow is a useful basis for automated Asset Studio templates. Do not assume Blender -Y always imports as Unity +Z: FBX forward/up, unit scaling, transform application and Unity importer settings determine the actual mapping. Establish an explicit meter-scale export profile and verify imported +Z forward, Y-up and local hinge/spin axes with a known asymmetric fixture. Applying rotation can change local axes; record authored rest transforms, and use explicit pivot empties or hierarchy nodes when axes must be invariant. Applying location after setting a custom pivot can relocate the origin; preserve source objects and transforms rather than destructively normalizing a production master.
- Crate: separate base and lid; hinge pivot on actual pin axis, closed rest pose, signed opening angle and sweep clearance. Animate relative to the rest rotation, not a universal absolute Euler rotation. Verify no intersections through the opening arc, local axis, collider behavior, interaction marker, open/closed visual state and late join. Host owns loot claim; lid animation is presentation.
- Wheel: distinguish upright prize wheel from horizontal roulette wheel and ball/pocket hierarchy. Specify axle, pointer position, sector centers (not merely start boundaries), index order, local rotation axis and direction. Validate all committed outcomes land on the correct sector/pocket from arbitrary starting rotation. Preserve probability/visual consistency and use no visual callback as payout authority. Need separate wheel stand, rotor, pointer and roulette ball parts as applicable.
- Radar/battery: keep tool body, dish, needle, battery and attachment/grip sockets separate with stable IDs and pivots. Separate socket mating datum from center of mass; Rigidbody centerOfMass may be independent of mesh origin. Export a copy of the detachable battery at the defined prefab datum without moving the master or losing its installed transform. Preserve body/part hierarchy and authored rest transforms; include explicit battery socket and orientation, appropriate collider, rigidbody mass and attached/detached states. The original steps do not specify all of these. No duplicate attached parts or arbitrary local spawn on reload. Reuse existing tool resource/ownership contracts.
- Studio handoff: automate origin placement, part naming, axis/scale checks, selection-only export, per-part material/UV/LOD consistency, sockets, pivots, collision bounds and reversible export copies using the existing trusted Blender pipeline. Generate a machine-readable asset contract and round-trip import fixture; test pivot sweep, spin alignment, attachment transform and battery detach/reconnect in actual Unity 6000.6.7f1. Preserve production assets and current Claude/Sol branches. No new paid dependency or manual substitute for unattended Studio acceptance.
- Acceptance: engine-free input context and save-reset tests; Unity Canvas wiring, two-process Escape/session behavior, offline pause, modal confirmation/cancel, controller/keyboard navigation, return-to-menu/rehost/rejoin, actual save failure and profile recovery. Blender/Unity round-trip on three graybox assets with exact transforms, axis and unit evidence, then installed Studio and gameplay integration separately. D-017 and existing task catalog remain authoritative. No tests run, no gameplay/asset implementation or roadmap changes by this intake; $0 additional budget.
