"""Static file projection for explicitly mounted roots, in ascending priority."""
from pathlib import Path
from hio4_source_graph import iter_source_files
from hio4_source_scan import parse, fields


def project_files(roots, folders, suffix, *, issues=None, shadowed=None):
    """A replace_path masks earlier layers, never siblings or the same layer."""
    active={}
    for layer,raw in enumerate(roots):
        root=Path(raw).resolve()
        if not root.is_dir():raise ValueError('来源目录不存在 '+str(root))
        descriptor=root/'descriptor.mod'
        masks=[]
        if descriptor.is_file():
            try:
                for mask in fields(parse(descriptor.read_text('utf-8-sig')),'replace_path'):
                    if not isinstance(mask,str) or not mask.strip('/\\ '):
                        raise ValueError('replace_path 需要有效的目录')
                    masks.append(mask.replace('\\','/').strip('/').casefold())
            except (OSError,ValueError,RecursionError) as exc:
                if issues is None:raise ValueError(str(descriptor)+' '+str(exc)) from exc
                issues.append(dict(file=str(descriptor),error=str(exc)))
                # A broken descriptor must not silently re-enable an inherited file.
                masks=['']
        if masks:
            for key in list(active):
                match=next((p for p in masks if not p or key==p or key.startswith(p+'/')),None)
                if match is not None:
                    prior=active.pop(key)
                    if shadowed is not None:
                        shadowed.append(dict(file=prior[1],layer=prior[0],by=layer,reason='replace_path',mask=match))
        for folder in folders:
            if root.name.lower()=='gfx':
                if not folder.startswith('gfx/'):continue
                directory=root/folder[4:]
                prefix='gfx/'
            else:
                directory=root/folder
                prefix=''
            for path in iter_source_files(directory,root):
                if path.suffix.lower()!=suffix:continue
                relative=prefix+path.relative_to(root).as_posix()
                key=relative.casefold()
                if key in active and shadowed is not None:
                    shadowed.append(dict(file=active[key][1],layer=active[key][0],by=layer,reason='same_path'))
                active[key]=(layer,relative,path)
    return [active[k] for k in sorted(active)]


def scripts(graph):
    if not hasattr(graph,'script_projection'):
        graph.script_shadowed=[]
        graph.script_projection=project_files(graph.roots,('common','history','events'),'.txt',
            issues=graph.errors,shadowed=graph.script_shadowed)
    return graph.script_projection
