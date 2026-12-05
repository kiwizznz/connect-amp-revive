import pcbnew
def apply(b):
    ds = b.GetDesignSettings()
    ds.m_ViasMinSize = pcbnew.FromMM(0.45); ds.m_MinThroughDrill = pcbnew.FromMM(0.2)
    ds.m_CopperEdgeClearance = pcbnew.FromMM(0.3); ds.m_TrackMinWidth = pcbnew.FromMM(0.15)
    ds.m_ViasMinAnnularWidth = pcbnew.FromMM(0.075); ds.m_HoleClearance = pcbnew.FromMM(0.2)
    nc = ds.m_NetSettings.m_DefaultNetClass; nc.SetClearance(pcbnew.FromMM(0.14)); nc.SetTrackWidth(pcbnew.FromMM(0.15))
