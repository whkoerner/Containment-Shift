using System;
using UnityEditor;
using UnityEngine;

namespace ContainmentShift.ProcGen.EditorTools
{
    public sealed class ShiftConsole : EditorWindow
    {
        private ShiftSession game;
        private string index = "0", message = "";
        private Vector2 scroll;

        [MenuItem("Tools/Containment Shift/Play coolant shift")]
        public static void Open() => GetWindow<ShiftConsole>("Pump Annex");

        private void StartShift()
        {
            if (!ulong.TryParse(index, out var start)) { message = "Enter a nonnegative index."; return; }
            try
            {
                game = ShiftSession.Start(start, ProcGenProfileAsset.LoadDefault());
                index = game.Index.ToString();
                message = "Reach the valve and bypass the leak. For a full repair, collect a kit, close the valve, patch and reopen the main.";
            }
            catch (Exception ex) { message = ex.Message; }
        }

        private void OnGUI()
        {
            scroll = EditorGUILayout.BeginScrollView(scroll);
            EditorGUILayout.LabelField("PUMP ANNEX    /    Solo training", EditorStyles.boldLabel);
            index = EditorGUILayout.TextField("Facility index", index);
            if (GUILayout.Button("Start or restart shift")) StartShift();
            if (game != null && GUILayout.Button("Next supported facility"))
            {
                index = (game.Index + 1).ToString();
                StartShift();
            }
            EditorGUILayout.HelpBox(message, MessageType.Info);
            if (game != null) DrawShift();
            EditorGUILayout.EndScrollView();
        }

        private void DrawShift()
        {
            var s = game.State;
            EditorGUILayout.LabelField($"Seed {game.Seed}    /    Room {game.Room}    /    Floor {game.Floor}");
            EditorGUILayout.LabelField($"Time {s.Tick / 10f:F1} s    /    Flow {s.FlowMlPerTick * 10} mL/s    /    Spill {s.SpilledMl} mL");
            EditorGUILayout.LabelField($"Heat {s.StoredHeatJ} J    /    Kit {s.HasRepairKit}    /    Route {s.Routing}");
            if (game.Outcome.HasValue)
            {
                EditorGUILayout.HelpBox(game.Outcome.Value.OptionalRepairComplete ?
                    "Extracted with the main repaired." : "Extracted on bypass. The main still needs repair.", MessageType.Info);
                return;
            }
            EditorGUILayout.HelpBox(s.HasStableCooling ? "Stable. Reach extraction." :
                $"Alarm {s.Alarms}. Restore flow, wait for heat to fall, then reset a tripped process at the gauge.",
                s.HasStableCooling ? MessageType.Info : MessageType.Warning);
            EditorGUILayout.LabelField("Move one room (+1 second)", EditorStyles.boldLabel);
            foreach (int adjacent in game.Neighbours)
                if (GUILayout.Button($"Enter room {adjacent}")) { game.Walk(adjacent); message = "Moved."; break; }
            if (GUILayout.Button("Wait one second")) game.Wait();
            EditorGUILayout.LabelField("Equipment and routes", EditorStyles.boldLabel);
            foreach (CoolingIntent action in Enum.GetValues(typeof(CoolingIntent)))
            {
                int target = game.Target(action);
                if (target < 0) continue;
                if (target != game.Room)
                    EditorGUILayout.LabelField($"{ObjectNames.NicifyVariableName(action.ToString())}   /   room {target} via {game.Next(target)}");
                else if (GUILayout.Button(ObjectNames.NicifyVariableName(action.ToString())))
                    message = game.Use(action).ToString();
            }
            if (game.Room != game.Exit) EditorGUILayout.LabelField($"Extraction   /   room {game.Exit} via {game.Next(game.Exit)}");
            else if (GUILayout.Button("Extract")) message = game.Extract() ? "Shift complete." : "Stabilize cooling first.";
        }
    }
}
