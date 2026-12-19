namespace ContainmentShift.ProcGen
{
    public static class PreviewCollision
    {
        public static bool Solid(ItemKind kind) => kind == ItemKind.Equipment || kind == ItemKind.Objective;
    }
}
