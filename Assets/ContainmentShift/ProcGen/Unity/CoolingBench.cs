using System;
using UnityEngine;

namespace ContainmentShift.ProcGen.Unity
{
    /// <summary>Isolated local acceptance panel for the P01-M04 model.</summary>
    public sealed class CoolingBench : MonoBehaviour
    {
        private CoolingSimulation simulation;
        private CoolingMission mission;
        private CoolingSnapshot shown;
        private string feedback;
        private bool extracted;
        private float pendingSeconds;

        private void Start()
        {
            if (System.Array.IndexOf(Environment.GetCommandLineArgs(), "-csCoolingSmoke") >= 0)
            {
                RunStandaloneSmoke();
                return;
            }
            ResetBench();
        }

        private void ResetBench()
        {
            var graph = CoolingGraph.Training();
            simulation = new CoolingSimulation(graph, true, (actor, _) => actor == 0);
            var layout = new FacilityLayout { Entry = 0, Extraction = 1 };
            layout.Rooms.Add(new Room { Id = 0 });
            layout.Rooms.Add(new Room { Id = 1 });
            layout.Connections.Add(new Connection { A = 0, B = 1, Kind = ConnectionKind.Door });
            var issue = CoolingMissionPlanner.TryPlan(layout, graph, ProcGenProfileAsset.LoadDefault(),
                ProcGenCalibration.Default, out mission, out _);
            if (issue != CoolingPlanIssue.None)
                throw new InvalidOperationException($"Training fixture failed mission validation ({issue}).");
            shown = simulation.Advance();
            pendingSeconds = 0;
            extracted = false;
            feedback = "Coolant is leaking. Recover stable flow, then extract.";
        }

        private void Update()
        {
            if (simulation == null || extracted) return;
            const float step = 1f / CoolingSimulation.TicksPerSecond;
            pendingSeconds = Mathf.Min(pendingSeconds + Time.unscaledDeltaTime, step * 4);
            while (pendingSeconds >= step)
            {
                pendingSeconds -= step;
                shown = simulation.Advance();
            }
        }

        private CoolingCommandResult Send(CoolingIntent intent, CoolingNodeKind target)
        {
            string id = simulation.Graph.Nodes[target].Id;
            var result = simulation.Apply(0, new CoolingCommand(intent, id, simulation.CommandRevision));
            feedback = result switch
            {
                CoolingCommandResult.Applied => "Command accepted.",
                CoolingCommandResult.MissingTool => "Collect the repair kit first.",
                CoolingCommandResult.Unsafe when intent == CoolingIntent.PatchMain => "Isolate the main line before patching.",
                CoolingCommandResult.Unsafe => "Restore stable flow and let the process cool before resetting.",
                CoolingCommandResult.NoChange => "Already in that state.",
                _ => $"Command rejected ({result})."
            };
            return result;
        }

        private void Extract()
        {
            if (!mission.CanExtract(1, shown)) return;
            CoolingOutcome outcome = mission.CaptureOutcome(1, shown);
            extracted = true;
            feedback = outcome.OptionalRepairComplete
                ? $"Extracted with main repaired. Spilled coolant {outcome.SpilledMl / 1000f:F1} L."
                : $"Extracted on bypass. Main still damaged. Spilled coolant {outcome.SpilledMl / 1000f:F1} L.";
        }

        private void OnGUI()
        {
            if (simulation == null) return;
            GUILayout.BeginArea(new Rect(12, 12, Mathf.Min(Screen.width - 24, 600), 365), GUI.skin.box);
            GUILayout.Label("Containment Shift • Coolant recovery");
            GUILayout.Label($"Pump {(shown.PumpPowered ? "powered" : "off")}   Valve {shown.Routing}   Flow {shown.FlowMlPerTick / 100f:F2} L/s");
            GUILayout.Label($"Tank {shown.InventoryMl / 1000f:F1} L   Spilled {shown.SpilledMl / 1000f:F1} L   Process heat {shown.StoredHeatJ} J");
            GUILayout.Label(shown.Alarms == CoolingAlarm.None ? "No alarms" : $"Alarm • {shown.Alarms}");
            GUILayout.Label(feedback);
            GUILayout.Space(8);
            GUI.enabled = !extracted;
            GUILayout.BeginHorizontal();
            Button("Power on", CoolingIntent.Energize, CoolingNodeKind.Breaker);
            Button("Power off", CoolingIntent.Deenergize, CoolingNodeKind.Breaker);
            Button("Reset process", CoolingIntent.ResetProcess, CoolingNodeKind.Gauge);
            GUILayout.EndHorizontal();
            GUILayout.BeginHorizontal();
            Button("Main line", CoolingIntent.OpenMain, CoolingNodeKind.Valve);
            Button("Bypass", CoolingIntent.OpenBypass, CoolingNodeKind.Valve);
            Button("Close valve", CoolingIntent.CloseValve, CoolingNodeKind.Valve);
            GUILayout.EndHorizontal();
            GUILayout.BeginHorizontal();
            Button("Collect repair kit", CoolingIntent.CollectKit, CoolingNodeKind.RepairKit);
            Button("Patch main", CoolingIntent.PatchMain, CoolingNodeKind.MainLine);
            GUILayout.EndHorizontal();
            GUI.enabled = !extracted && mission.CanExtract(1, shown);
            if (GUILayout.Button("Extract")) Extract();
            GUI.enabled = true;
            if (GUILayout.Button("Restart bench")) ResetBench();
            GUILayout.EndArea();
        }

        private void Button(string label, CoolingIntent intent, CoolingNodeKind target)
        {
            if (GUILayout.Button(label)) Send(intent, target);
        }

        private void RunStandaloneSmoke()
        {
            try
            {
                ResetBench();
                Require(mission.VerifiedRoutes.Count == 2, "shipped profile enables both plans");
                Require(shown.Alarms.HasFlag(CoolingAlarm.Leak), "initial leak");
                Require(Send(CoolingIntent.Deenergize, CoolingNodeKind.Breaker) == CoolingCommandResult.Applied, "breaker off");
                shown = simulation.Advance();
                Require(shown.FlowMlPerTick == 0 && shown.Alarms.HasFlag(CoolingAlarm.NoPower), "gauge follows breaker");
                Require(Send(CoolingIntent.Energize, CoolingNodeKind.Breaker) == CoolingCommandResult.Applied, "breaker on");
                for (int i = 0; i < 70; i++) shown = simulation.Advance();
                Require(shown.ProcessTripped, "leak causes trip");
                Require(Send(CoolingIntent.OpenBypass, CoolingNodeKind.Valve) == CoolingCommandResult.Applied, "bypass");
                for (int i = 0; i < 30; i++) shown = simulation.Advance();
                Require(Send(CoolingIntent.ResetProcess, CoolingNodeKind.Gauge) == CoolingCommandResult.Applied, "reset");
                shown = simulation.Advance();
                Extract();
                Require(extracted && shown.MainDamaged, "extract on operational bypass");
                ResetBench();
                Require(Send(CoolingIntent.CollectKit, CoolingNodeKind.RepairKit) == CoolingCommandResult.Applied, "tool");
                Require(Send(CoolingIntent.CloseValve, CoolingNodeKind.Valve) == CoolingCommandResult.Applied, "isolate");
                Require(Send(CoolingIntent.PatchMain, CoolingNodeKind.MainLine) == CoolingCommandResult.Applied, "patch");
                Require(Send(CoolingIntent.OpenMain, CoolingNodeKind.Valve) == CoolingCommandResult.Applied, "main line");
                shown = simulation.Advance();
                Extract();
                Require(extracted && !shown.MainDamaged && shown.FlowMlPerTick == 300, "extract with repaired main");
                Debug.Log("CS_COOLING_SMOKE PASS profile, breaker, alarm, trip, bypass, repair and extraction");
                Application.Quit(0);
            }
            catch (Exception error)
            {
                simulation = null;
                Debug.LogException(error);
                Application.Quit(1);
            }
        }

        private static void Require(bool success, string step)
        {
            if (!success) throw new InvalidOperationException("Cooling smoke failed: " + step);
        }
    }
}
