"""Restore Project Pilot's four optional timers. With no arguments, only audit."""
import argparse
import os
from pathlib import Path
import stat
import subprocess as sp
import sys

ROOT = Path(__file__).resolve().parents[1]
USER_DIR = Path.home() / '.config/systemd/user'
SYSTEM_DIR = Path('/etc/systemd/system')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def output(*args):
    return sp.check_output(args, text=True, cwd=ROOT, timeout=15).strip()


def units(system):
    names = ('apt', 'docker') if system else ('maintenance', 'caches')
    folder = ROOT/'scripts/system' if system else ROOT/'scripts'
    return [folder/f'project-pilot-{name}.{kind}'
            for name in names for kind in ('service', 'timer')]


def preflight(system, install):
    dest = SYSTEM_DIR if system else USER_DIR
    uid = os.getuid()
    if system and install:
        require(ROOT.stat().st_uid == uid and ROOT.is_relative_to(Path.home()),
                'Utiliser un clone personnel vérifié du compte administrateur.')
        for name in ('docker', 'apt-get'):
            require(os.access('/usr/bin/' + name, os.X_OK), f'Outil absent : {name}')
    if not system:
        live = Path.home()/'tools/project-pilot'
        require((Path.home()/'.local/bin/project').resolve() == live/'project'
                and os.access(live/'project', os.X_OK), 'Installer Project Pilot dans ~/tools/project-pilot.')
        require(output('/usr/bin/loginctl', 'show-user', str(uid), '-p', 'Linger', '--value') == 'yes',
                'Activer le maintien du compte avec loginctl enable-linger.')
        if install:
            require(ROOT == live and (Path.home()/'projects').is_dir(),
                    'Vérifier ~/tools/project-pilot et ~/projects.')
    require(dest.resolve() == dest, f'Chemin symbolique refusé : {dest}')
    for src in units(system):
        dst = dest/src.name
        require(src.resolve() == src and src.is_file(), f'Source invalide : {src}')
        if install:
            tracked = sp.check_output(['/usr/bin/git', 'show', 'HEAD:' + str(src.relative_to(ROOT))],
                                      cwd=ROOT, timeout=15)
            require(tracked == src.read_bytes(), f'Source modifiée : {src.name}')
        if dst.is_symlink() or dst.exists():
            info = dst.lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_uid == (0 if system else uid)
                    and not info.st_mode & 0o022 and dst.read_bytes() == src.read_bytes(),
                    f'Conflit, fichier conservé : {dst}')
        else:
            require(install, f'Unité absente : {dst}')
    return dest


def handle(system, install=False):
    dest = preflight(system, install)
    files = units(system)
    timers = [p.name for p in files if p.suffix == '.timer']
    scope = '--system' if system else '--user'
    ctl = ['/usr/bin/systemctl', scope, '--no-pager']
    if install:
        prefix = ['/usr/bin/sudo', '--'] if system else []
        sp.run(['/usr/bin/systemd-analyze', scope, 'verify', *files], check=True)
        if not system:
            dest.mkdir(mode=0o700, parents=True, exist_ok=True)
        for src in files:
            if not (dest/src.name).exists():
                sp.run([*prefix, '/usr/bin/install', '-m', '0644', src, dest/src.name], check=True)
        sp.run([*prefix, *ctl, 'daemon-reload'], check=True)
    for src in files:
        fragment = output(*ctl, 'show', '-p', 'FragmentPath', '--value', src.name)
        require(fragment == str(dest/src.name), f'Unité inattendue : {src.name}')
        require(not output(*ctl, 'show', '-p', 'DropInPaths', '--value', src.name),
                f'Surcharge systemd à examiner : {src.name}')
    if install:
        sp.run([*prefix, *ctl, 'enable', '--now', *timers], check=True)
    for timer in timers:
        require(output(*ctl, 'is-enabled', timer) == 'enabled', f'Non activé au démarrage : {timer}')
        require(output(*ctl, 'is-active', timer) == 'active', f'Inactif : {timer}')
        print(f'OK  {timer}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--install-user', action='store_true', help='Install and enable maintenance and caches')
    mode.add_argument('--install-system', action='store_true', help='Install and enable host-wide APT and Docker timers')
    args = parser.parse_args()
    require(os.getuid() != 0, 'Lancer sans sudo. Seules les commandes système nécessaires utilisent sudo.')
    if args.install_user or args.install_system:
        handle(args.install_system, install=True)
    else:
        handle(False)
        handle(True)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, sp.SubprocessError) as exc:
        sys.exit(f'Contrôle interrompu — {exc}')
