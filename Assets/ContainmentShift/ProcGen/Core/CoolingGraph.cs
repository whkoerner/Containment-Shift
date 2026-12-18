using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;

namespace ContainmentShift.ProcGen
{
    public enum CoolingNodeKind { Supply, Breaker, Reservoir, Pump, Valve, MainLine, Bypass, Exchanger, Gauge, RepairKit }
    public enum CoolingLinkKind { Power, Coolant, Reading }
    public enum CoolantRouting { Main, Bypass, Closed }
    public enum CoolingVariant { SingleExchanger, BypassExchanger }

    public readonly struct CoolingNode
    {
        public CoolingNode(CoolingNodeKind kind, string id, int room)
        {
            Kind = kind;
            Id = id;
            Room = room;
        }
        public CoolingNodeKind Kind { get; }
        public string Id { get; }
        public int Room { get; }
    }

    public readonly struct CoolingLink
    {
        internal CoolingLink(CoolingNodeKind from, CoolingNodeKind to, CoolingLinkKind kind)
        {
            From = from;
            To = to;
            Kind = kind;
        }
        public CoolingNodeKind From { get; }
        public CoolingNodeKind To { get; }
        public CoolingLinkKind Kind { get; }
    }

    public sealed class CoolingGraph
    {
        private readonly ReadOnlyDictionary<CoolingNodeKind, CoolingNode> nodes;
        private readonly ReadOnlyCollection<CoolingLink> links;

        public CoolingGraph(CoolingVariant variant, IEnumerable<CoolingNode> bindings)
        {
            if (!Enum.IsDefined(typeof(CoolingVariant), variant)) throw new ArgumentOutOfRangeException(nameof(variant));
            if (bindings == null) throw new ArgumentNullException(nameof(bindings));

            var map = new Dictionary<CoolingNodeKind, CoolingNode>();
            var ids = new HashSet<string>(StringComparer.Ordinal);
            foreach (var node in bindings)
            {
                if (!Enum.IsDefined(typeof(CoolingNodeKind), node.Kind) || node.Room < 0 ||
                    string.IsNullOrWhiteSpace(node.Id) || node.Id.Length > 96 || !ids.Add(node.Id) ||
                    !map.TryAdd(node.Kind, node))
                    throw new ArgumentException("Cooling graph has an invalid or duplicate node.", nameof(bindings));
            }
            foreach (CoolingNodeKind kind in Enum.GetValues(typeof(CoolingNodeKind)))
                if (kind != CoolingNodeKind.RepairKit && !map.ContainsKey(kind))
                    throw new ArgumentException($"Cooling graph is missing {kind}.", nameof(bindings));

            Variant = variant;
            nodes = new ReadOnlyDictionary<CoolingNodeKind, CoolingNode>(map);
            var edges = new List<CoolingLink>
            {
                new CoolingLink(CoolingNodeKind.Supply, CoolingNodeKind.Breaker, CoolingLinkKind.Power),
                new CoolingLink(CoolingNodeKind.Breaker, CoolingNodeKind.Pump, CoolingLinkKind.Power),
                new CoolingLink(CoolingNodeKind.Reservoir, CoolingNodeKind.Pump, CoolingLinkKind.Coolant),
                new CoolingLink(CoolingNodeKind.Pump, CoolingNodeKind.Valve, CoolingLinkKind.Coolant),
                new CoolingLink(CoolingNodeKind.Valve, CoolingNodeKind.MainLine, CoolingLinkKind.Coolant),
                new CoolingLink(CoolingNodeKind.Valve, CoolingNodeKind.Bypass, CoolingLinkKind.Coolant),
                new CoolingLink(CoolingNodeKind.MainLine, CoolingNodeKind.Exchanger, CoolingLinkKind.Coolant),
                new CoolingLink(CoolingNodeKind.Exchanger, CoolingNodeKind.Reservoir, CoolingLinkKind.Coolant),
                new CoolingLink(CoolingNodeKind.Pump, CoolingNodeKind.Gauge, CoolingLinkKind.Reading)
            };
            // BypassExchanger has a locally cooled return, so it has a different route and transfer capacity.
            edges.Add(new CoolingLink(CoolingNodeKind.Bypass, variant == CoolingVariant.SingleExchanger
                ? CoolingNodeKind.Exchanger : CoolingNodeKind.Reservoir, CoolingLinkKind.Coolant));
            links = edges.AsReadOnly();
            BypassFlowMlPerTick = edges.Single(edge => edge.From == CoolingNodeKind.Bypass).To ==
                CoolingNodeKind.Exchanger ? 165 : 195;
        }

        public CoolingVariant Variant { get; }
        public IReadOnlyDictionary<CoolingNodeKind, CoolingNode> Nodes => nodes;
        public IReadOnlyList<CoolingLink> Links => links;
        internal int BypassFlowMlPerTick { get; }

        public static CoolingGraph Training(CoolingVariant variant = CoolingVariant.SingleExchanger)
        {
            return new CoolingGraph(variant, Enum.GetValues(typeof(CoolingNodeKind)).Cast<CoolingNodeKind>()
                .Select(kind => new CoolingNode(kind, "training/" + kind.ToString().ToLowerInvariant(), 0)));
        }
    }
}
