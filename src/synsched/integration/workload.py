def from_metadata(meta,arrival=0,priority=0,pid=None):
    """Translate estimated alternating CPU/I/O blocks to simulator bursts."""
    bursts=[]
    for b in meta['burst_sequence']:
        if isinstance(b,dict): bursts.append(b['io'])
        else: bursts.append(b)
    if not bursts or isinstance(meta['burst_sequence'][-1],dict): bursts.append(1)
    return {'pid':pid or meta['program_name'],'arrival':arrival,'priority':priority,'bursts':bursts}
