"""Lire une adresse d'Internet sans se laisser piéger.

Seulement du https, jamais une adresse interne, une taille et une durée bornées, une demande par seconde
et par site, renvois compris.
"""
import contextlib
import http.client
import ipaddress
import re
import socket
import threading
import time
import urllib.parse
import zlib
from collections.abc import Callable

AGENT = "195EyesBot/1.0 (https://195-eyes.com/robot; contact@195-eyes.com)"
MAXIMUM = 60 * 1024 * 1024
RENVOIS = 5
ADRESSES = 3
PERMIS = "/%:=&?~#+!$,;'@()*[]"
# IPv6 qui cachent une adresse IPv4 : leur vraie destination ne se lit pas.
_DEGUISEES = [ipaddress.ip_network(r) for r in ("64:ff9b::/96", "64:ff9b:1::/48", "::/96", "2002::/16", "2001::/32", "fec0::/10", "::ffff:0:0:0/96")]

# Les noms du milieu qui n'appartiennent à aucun journal : « exemple.co.uk », « exemple.com.br ».
SECONDS = frozenset("com co org or net ne gov gob gouv go gv edu ac sch mil nom ltd plc res firm".split())

_verrou = threading.Lock()
_prochain: dict[str, float] = {}


class Refus(Exception):
    """L'adresse ne sera pas lue : interdite, trop lourde ou absente."""

    def __init__(self, raison: str, code: int = 0):
        super().__init__(raison)
        self.code = code


def _publique(adresse: str) -> bool:
    a = ipaddress.ip_address(adresse.split("%")[0])
    a = getattr(a, "ipv4_mapped", None) or a
    return a.is_global and not a.is_multicast and not any(a in r for r in _DEGUISEES if r.version == a.version)


def verifier(url: str) -> str:
    """Rend le nom du site, ou refuse l'adresse."""
    try:
        p = urllib.parse.urlsplit(url)
        hote, port = p.hostname, p.port
    except ValueError as e:
        raise Refus("adresse illisible") from e
    if p.scheme != "https" or not hote or p.username or p.password or port not in (None, 443) or re.search(r"[\x00-\x20\x7f]", url):
        raise Refus("adresse non permise")
    with contextlib.suppress(ValueError):
        ipaddress.ip_address(hote)
        raise Refus("adresse non permise")  # un journal a un nom ; une adresse en chiffres n'est jamais la sienne
    try:
        adresses = {i[4][0] for i in socket.getaddrinfo(hote, 443, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError) as e:
        raise Refus("site introuvable") from e
    if not adresses or not all(_publique(a) for a in adresses):
        raise Refus("adresse interne")
    return hote.lower()


def _famille(hote: str) -> str:
    """« ar.exemple.kg » et « ru.exemple.kg » sont le même journal, sur la même machine : une seule file d'attente."""
    p = hote.split(".")
    return ".".join(p[-3:] if len(p) > 2 and len(p[-1]) == 2 and p[-2] in SECONDS else p[-2:])


def attendre(site: str) -> None:
    """Une demande par seconde au plus vers un même site, sous-domaines compris."""
    site = _famille(site)
    with _verrou:
        depart = max(time.monotonic(), _prochain.get(site, 0.0))
        _prochain[site] = depart + 1.0
    time.sleep(max(0.0, depart - time.monotonic()))


def _brancher(hote: str, port: int, delai: float, fin: float) -> socket.socket:
    """Trois adresses au plus, dans le temps qui reste : un site aux cent adresses muettes ne bloque pas la machine."""
    panne: OSError = OSError("aucune adresse")
    for famille, genre, protocole, _, adresse in socket.getaddrinfo(hote, port, type=socket.SOCK_STREAM)[:ADRESSES]:
        reste = min(delai, fin - time.monotonic())
        if reste <= 0:
            raise TimeoutError
        if not _publique(adresse[0]):
            raise Refus("adresse interne")
        prise = socket.socket(famille, genre, protocole)
        prise.settimeout(reste)
        try:
            prise.connect(adresse)
        except OSError as e:
            prise.close()
            panne = e
        else:
            return prise
    raise panne


class _Connexion(http.client.HTTPSConnection):
    """Contrôle l'adresse où l'on est vraiment connecté, avant de lui dire un mot : le nom a pu en changer."""

    prise = None  # ce que la minuterie peut couper
    expire = False
    fin = 0.0

    def connect(self):
        self.sock = _brancher(self.host, self.port, self.timeout, self.fin)
        if not _publique(self.sock.getpeername()[0]):
            self.close()
            raise Refus("adresse interne")
        self.prise = self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host, do_handshake_on_connect=False)
        if self.expire:
            raise TimeoutError
        self.sock.do_handshake()


def _couper(c: _Connexion) -> None:
    """L'heure est passée : on ferme, même si le site envoie encore un octet de temps en temps."""
    c.expire = True
    if c.prise is not None:
        with contextlib.suppress(OSError):
            socket.socket.shutdown(c.prise, socket.SHUT_RDWR)


def _demander(url: str, entetes: dict, maximum: int, delai: float, fin: float, donnees: bytes | None = None) -> tuple[int, dict, bytes]:
    p = urllib.parse.urlsplit(url)
    chemin = urllib.parse.quote((p.path or "/") + (f"?{p.query}" if p.query else ""), safe=PERMIS)
    c = _Connexion(verifier(url), 443, timeout=max(1.0, min(delai, fin - time.monotonic())))
    c.fin = fin
    minuterie = threading.Timer(max(0.0, fin - time.monotonic()), _couper, [c])
    minuterie.daemon = True
    minuterie.start()
    try:
        c.request("GET" if donnees is None else "POST", chemin, donnees, {"user-agent": AGENT, "accept": "*/*", "connection": "close", **{k.lower(): v for k, v in entetes.items()}})
        r = c.getresponse()
        tetes: dict[str, str] = {}
        for k, v in r.getheaders():  # un en-tête répété garde toutes ses valeurs : un refus peut être dans la première
            k = k.lower()
            tetes[k] = f"{tetes[k]}, {v}" if k in tetes and k not in ("location", "content-type") else tetes.get(k, v)
        if r.status != 200:
            return r.status, tetes, b""  # le corps d'un renvoi ou d'une erreur n'est jamais lu
        contenu = bytearray()
        while morceau := r.read1(65536):
            contenu += morceau
            if len(contenu) > maximum:
                raise Refus("trop lourd")
            if time.monotonic() >= fin:
                raise TimeoutError
        if time.monotonic() >= fin:  # coupé par la minuterie : ce qui est arrivé n'est pas entier
            raise TimeoutError
        if r.length:
            raise http.client.IncompleteRead(bytes(contenu), r.length)
        return 200, tetes, bytes(contenu)
    finally:
        minuterie.cancel()
        c.close()


def ouvrir(contenu: bytes, tetes: dict, maximum: int) -> bytes:
    """Le contenu en clair. Nous demandons du texte simple ; certains sites le serrent quand même. Une forme inconnue est un refus, pas une page vide."""
    forme = tetes.get("content-encoding", "").strip().lower()
    if forme in ("", "identity"):
        return contenu
    if forme not in ("gzip", "x-gzip", "deflate"):
        raise Refus("compression inconnue")
    # 47 : gzip ou zlib, selon les premiers octets ; -15 : « deflate » nu, que d'anciens serveurs envoient.
    for forme_z in (47, -15):
        z = zlib.decompressobj(forme_z)
        try:
            clair = z.decompress(contenu, maximum + 1)
        except zlib.error:
            continue
        if len(clair) > maximum:
            raise Refus("trop lourd")
        if z.eof and not z.unused_data:  # ce qui suit la fin annoncée n'est pas lu : peut-être un refus
            return clair
    raise Refus("compression illisible")


def lire(url: str, maximum: int = MAXIMUM, delai: float = 40, essais: int = 3, entetes: dict | None = None, donnees: bytes | None = None,
         refuse: Callable[[str], str] | None = None) -> tuple[bytes, dict]:
    """Rend (contenu, en-têtes), avec l'adresse vraiment lue sous « :adresse », et « :clair » si un renvoi menait en « http ». Refus si l'adresse est absente, fermée, trop lourde ou trop lente. « donnees » : la question à envoyer.

    « refuse » reçoit chaque adresse où le site nous renvoie, avant toute demande, et dit pourquoi nous n'irons pas (rien : on y va).
    Une adresse permise peut renvoyer vers une adresse interdite."""
    raison, code, clair = "", 0, {}
    for essai in range(1, essais + 1):
        suite, fin = url, time.monotonic() + delai * 3  # tout compris : connexion, renvois, attente, lecture
        try:
            for _ in range(RENVOIS + 1):
                attendre(verifier(suite))
                if time.monotonic() >= fin:
                    raise TimeoutError
                code, tetes, contenu = _demander(suite, entetes or {}, maximum, delai, fin, donnees)
                if code == 200:
                    return contenu, tetes | {":adresse": suite} | clair
                if donnees is None and code in (301, 302, 303, 307, 308) and tetes.get("location"):
                    # Les en-têtes arrivent lus en latin-1 : on retrouve les octets, puis on les code.
                    ou = urllib.parse.quote(tetes["location"].strip().encode("latin-1", "replace"), safe=PERMIS)
                    suite = urllib.parse.urldefrag(urllib.parse.urljoin(suite, ou))[0]
                    if suite.startswith("http://"):
                        suite, clair = "https" + suite[4:], {":clair": "1"}  # jamais en clair : on essaie la même adresse, chiffrée
                    if refuse and (motif := refuse(suite)):
                        raise Refus(f"renvoi fermé : {motif}")
                    continue
                break
            else:
                raise Refus("trop de renvois")
            raison = f"réponse {code}"
            if code not in (408, 429, 500, 502, 503, 504):
                raise Refus(raison, code)
        except (OSError, ValueError, http.client.HTTPException) as e:
            raison, code = type(e).__name__, 0
        if essai < essais:
            time.sleep(2**essai)
    raise Refus(raison, code)
