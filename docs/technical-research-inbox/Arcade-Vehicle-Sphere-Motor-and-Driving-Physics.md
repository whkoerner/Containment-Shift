# Arcade vehicle controller — sphere motor and visual body

Status: owner-supplied technical research, 2026-12-19. Inbox candidate only; not compiled, benchmarked or integrated. Related: [Vehicle Unlocks, Garage and First-Person Driving](Vehicle-Unlocks-Garage-and-First-Person-Driving.md), [Casino Vehicle Rewards and Roguelike Architecture](Casino-Vehicle-Rewards-and-Roguelike-Architecture.md), [D-017 / PR #33](https://github.com/whkoerner/Containment-Shift/pull/33), P06-M02-T03.

## Original pasted research

To build a snappy, reliable arcade vehicle controller without spending days tuning suspension math, use a single sphere Rigidbody for physics paired with a decoupled 3D car body mesh that follows and tilts visually.
Standard Unity WheelColliders are notoriously finicky and prone to flipping or jittering. The "Sphere-Motor" method is the industry standard for lightweight arcade driving because it glides smoothly over ramps, never flips upside down, and plugs right into the VehicleSeat script you just set up.

1. Hierarchy Setup for Your Vehicle Prefab

Build your vehicle prefab with two separate root-level pieces inside an empty parent container:
1. Car_Parent (Empty GameObject): Holds VehicleSeat.cs and ArcadeCarController.cs.
2. MotorSphere (Child): A standard 3D Sphere with its MeshRenderer disabled, a SphereCollider, a Rigidbody, and a Physic Material (set Dynamic/Static Friction to 0 and Bounciness to 0 so it doesn't snag on walls).
3. CarVisuals (Child): Your 3D car body mesh, driver seat (driverSeatPoint), exit point (exitPoint), and 4 wheel meshes. Remove all colliders from the visual meshes so they don't fight the sphere.

2. The C# Script (ArcadeCarController.cs)

Attach this to Car_Parent and assign it to the carController slot on your VehicleSeat script (make sure it starts unchecked/disabled in the Inspector).

```csharp
using UnityEngine;

public class ArcadeCarController : MonoBehaviour
{
    [Header("References")]
    public Rigidbody motorSphere;         // Assign the child Sphere Rigidbody
    public Transform carVisuals;          // Assign the child 3D Car Body
    public Transform[] frontWheels;       // Assign FL and FR wheel meshes for steering
    public Transform[] allWheels;         // Assign all 4 wheel meshes for spinning
    public LayerMask groundLayer;

    [Header("Arcade Driving Feel")]
    public float forwardAccel = 80f;
    public float reverseAccel = 45f;
    public float maxSpeed = 35f;
    public float turnStrength = 140f;
    public float gravityForce = 30f;
    public float driftGrip = 0.92f;       // Lower = more slide/drift (0.85 to 0.98)

    [Header("Visual Polish")]
    public float bodyTiltAmount = 12f;    // How much the car leans in turns
    public float groundRayLength = 1.1f;

    private float moveInput;
    private float turnInput;
    private bool isGrounded;

    void Start()
    {
        // Unparent the sphere at runtime so physics moves independently
        motorSphere.transform.SetParent(null);
    }

    void Update()
    {
        // 1. Read WASD / Arrow Inputs
        moveInput = Input.GetAxis("Vertical");
        turnInput = Input.GetAxis("Horizontal");

        // 2. Snap visual body to the invisible physics sphere
        carVisuals.position = motorSphere.position - new Vector3(0f, 0.5f, 0f);

        // 3. Steer car rotation only while moving
        float speedFactor = Mathf.Clamp01(motorSphere.linearVelocity.magnitude / 5f);
        float reverseFlip = Vector3.Dot(motorSphere.linearVelocity, carVisuals.forward) < -0.1f ? -1f : 1f;

        if (isGrounded)
        {
            float turnAmount = turnInput * turnStrength * speedFactor * reverseFlip * Time.deltaTime;
            carVisuals.Rotate(0f, turnAmount, 0f, Space.World);
        }

        AnimateWheelsAndBody();
    }

    void FixedUpdate()
    {
        // Check if on ground
        isGrounded = Physics.Raycast(motorSphere.position, Vector3.down, groundRayLength, groundLayer);

        if (isGrounded)
        {
            motorSphere.linearDamping = 3f;

            // Apply forward/reverse force
            float accel = moveInput > 0 ? forwardAccel : reverseAccel;
            if (Mathf.Abs(moveInput) > 0.05f && motorSphere.linearVelocity.magnitude < maxSpeed)
            {
                motorSphere.AddForce(carVisuals.forward * moveInput * accel, ForceMode.Acceleration);
            }

            // Kill sideways sliding based on driftGrip (keeps turns tight)
            Vector3 localVel = carVisuals.InverseTransformDirection(motorSphere.linearVelocity);
            localVel.x *= driftGrip;
            motorSphere.linearVelocity = carVisuals.TransformDirection(localVel);
        }
        else
        {
            // Extra gravity in mid-air so jumps feel weighty, not floaty
            motorSphere.linearDamping = 0.1f;
            motorSphere.AddForce(Vector3.down * gravityForce, ForceMode.Acceleration);
        }
    }

    private void AnimateWheelsAndBody()
    {
        // Tilt car body left/right when cornering
        float targetRoll = -turnInput * bodyTiltAmount * Mathf.Clamp01(motorSphere.linearVelocity.magnitude / 10f);
        Quaternion targetRot = Quaternion.Euler(carVisuals.eulerAngles.x, carVisuals.eulerAngles.y, targetRoll);
        carVisuals.rotation = Quaternion.Slerp(carVisuals.rotation, targetRot, Time.deltaTime * 8f);

        // Turn front wheels visually
        foreach (Transform wheel in frontWheels)
        {
            wheel.localRotation = Quaternion.Euler(wheel.localEulerAngles.x, turnInput * 30f, 0f);
        }

        // Spin all 4 wheels forward based on speed
        float spinSpeed = Vector3.Dot(motorSphere.linearVelocity, carVisuals.forward) * 100f * Time.deltaTime;
        foreach (Transform wheel in allWheels)
        {
            wheel.Rotate(spinSpeed, 0f, 0f, Space.Self);
        }
    }

    void OnDestroy()
    {
        // Clean up unparented sphere when GarageSpawner swaps vehicles
        if (motorSphere != null) Destroy(motorSphere.gameObject);
    }
}
```

Use code with caution.

Quick Tuning Tips in the Inspector

• Rigidbody Settings (MotorSphere): Set Mass to 50, Freeze Rotation on X, Y, and Z (otherwise the sphere's spin will mess with physics), and set Collision Detection to Continuous so you never clip through walls at high speeds.
• First-Person Camera Look Inside Car: Since your player's camera is parented to driverSeatPoint when seated, re-enable your player's mouse-look script (with clamped horizontal angles like -80° to +80°) inside VehicleSeat.EnterVehicle() so the player can look out the side windows while driving.
• Unity Version Note: The script uses linearVelocity and linearDamping (Unity 6+). If you are on Unity 2022 or older, rename those to velocity and drag.
Now that your Casino and Drivable Vehicle

## Integration and review notes (separate from original)

- Source ends mid-sentence; no continuation inferred. The sphere motor is an arcade-driving candidate, not a verified industry standard or a guarantee against flipping, tunneling or jitter. Continuous collision detection does not eliminate every collision failure. Compare against the earlier WheelCollider baseline on the same course, with the same input and hardware. No new dependency needed for either prototype.
- Important lifecycle issue: disabling ArcadeCarController when the driver exits also stops visual following, ground handling and damping updates, but the detached Rigidbody can continue moving. Separate always-running vehicle simulation/presentation from driver input enablement. Define parking, braking, unattended motion, despawn, scene cleanup and network ownership explicitly. Keep a coherent authoritative vehicle identity and transforms; avoid untracked root objects and orphaned physics bodies. Test spawn, enter, drive, exit while moving, re-enter, replacement, reload and disconnect.
- Collision fit: a single sphere does not cover the entire car or truck footprint. Bumpers, sides and overhangs can intersect walls or players. Compare bounded compound colliders or a capsule/chassis approach if the simple motor cannot meet collision and clearance requirements. Maintain a stable ground/heading frame independent of visual body roll; project drive and lateral grip onto the actual ground tangent. Ground checks should account for radius, slopes, steps, edge contacts, trigger exclusion and self-hits. Derive visual offset from the prefab geometry rather than a universal 0.5 m constant.
- Dynamics: move authoritative steering, force and heading updates into the physics tick; sample input separately and interpolate visual poses. The sample drives using the visually tilted transform and modifies local velocity directly, so roll can couple into vertical/sideways motion. Lower driftGrip actually retains LESS lateral velocity, reducing slide, contrary to its comment. Normalize lateral damping by timestep. The speed condition is not a hard cap and does not distinguish forward, reverse, vertical and lateral speed. Test acceleration, braking, reverse, max speed, slopes, ramps, jumps, wall contacts and varying frame/physics rates. Treat all numbers as tuning proposals; 35 m/s is 126 km/h and may be excessive for a small town. Verify gravity/damping and collision modes on the project Unity pin.
- Presentation: separate steering pivot, wheel spin pivot and body roll pivot. Use wheel radius to derive angular travel; preserve authored local orientations and avoid Euler accumulation artifacts. Provide suspension/ground alignment and avoid visible hovering, clipping and camera jitter. Keep camera yaw/pitch independent of physics and respect player comfort settings; avoid inheriting body roll by default. Restore normal movement and camera state safely after exit.
- Multiplayer: reuse existing Input System, NGO and host-authoritative vehicle/seat leases. The sample legacy Input.GetAxis and unparented local Rigidbody are not a validated multiplayer implementation. Only the authorized driver sends bounded control inputs; the authority advances physics, validates seat/ownership, replicates state and handles reconnect. Visual interpolation is local; physics results need not be deterministic across clients. Do not use Camera.main as authenticated identity or let local animations grant ownership. Preserve solo with the same authority/domain model.
- Art contract: provide meter scale, wheelbase, track, wheel radius, chassis bounds, seat/exit anchors, cockpit camera, body/steering/spin pivots, visual mesh and collision specification, material/LOD/provenance data. Cars and trucks can share an interface but need category-specific dimensions and tuning; motorcycles require a separately tested two-wheel/balance model. Use free licensed or original assets.
- Acceptance: prototype one graybox car using both approaches before committing to either. Measure controllability, collision fit, stop distance, frame-rate consistency, spawn/cleanup, safe exits, standalone performance, two-player driver contention/rejoin and user driving feel. Use actual Unity 6000.6.7f1 tests and record exact SHA; this intake itself contains no executed tests. Keep D-017 casino-win purchase entitlement intact; $0 additional budget and no changes to active gameplay or Studio branches.
