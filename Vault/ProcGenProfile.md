# ProcGen owner profile

- [CS_ProcGen_Profile_v1.json](https://github.com/whkoerner/Containment-Shift/blob/6fd98ef5a9ca916679ff9d69b8028456102bbd4f/Assets/ContainmentShift/ProcGen/Unity/Resources/ProcGen/CS_ProcGen_Profile_v1.json) is the canonical owner default.
- [CS_ProcGen_Design_Spec_v1.md](https://github.com/whkoerner/Containment-Shift/blob/6fd98ef5a9ca916679ff9d69b8028456102bbd4f/docs/procgen/CS_ProcGen_Design_Spec_v1.md) records the proposed mappings.
- [Read-only API and compatibility](https://github.com/whkoerner/Containment-Shift/blob/6fd98ef5a9ca916679ff9d69b8028456102bbd4f/docs/procgen/PROFILE_CONTRACT.md) describes use in the Claude stack.

At the profile milestone all 104 scores pass verification. At the coolant milestone `fluid_variation`, `engineering_solutions`, and `alternative_completion` are Partial. The other 101 are Deferred. The covered keys select a bounded coolant catalog and cap the number of verified mission routes. The remaining engineering priorities await subsystem consumption. See [[CurrentStatus]] for evidence and assignment boundaries.

The [cooling handoff](https://github.com/whkoerner/Containment-Shift/blob/94258b0c0bc0d0cb5fcb3367c98df6022aa30a52/docs/procgen/COOLING_HANDOFF.md) describes this first consumption of the profile.

All 104 exact default ratings passed Unity EditMode and plain .NET. The Linux player loaded the shipped default and confirmed both training routes. The runtime profile is schema 2 with SHA-256, and the source profile remains schema 1. Evidence [run 50222692757](https://github.com/whkoerner/Containment-Shift/actions/runs/50222692757).
