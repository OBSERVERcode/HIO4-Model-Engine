def icon_modes(record):
    pool = record.get('add_to_pool', True)
    default = record.get('default_for_chassis', False)
    if type(pool) is not bool or type(default) is not bool:
        raise ValueError('图标绑定选项必须为开关')
    return pool, default

