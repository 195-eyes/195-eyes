"""Lire une adresse d'Internet sans se laisser piéger.

Seulement du https, jamais une adresse interne, une taille bornée, une demande par seconde et par site.
"""
import http.client
import ipaddress
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

AGENT = "195EyesBot/1.0 (https://195-eyes.com/robot; contact@195-eyes.com)"
MAXIMUM = 60 * 1024 * 1024

_verrou = threading.Lock()
_prochain: dict[str, float] = {}


class Refus(Exception):
    """L'adresse ne sera pas lue : interdite, trop lourde ou absente."""


def _publique(adresse: str) -> bool:
    a = ipaddress.ip_address(adresse.split("%")[0])
    a = getattr(a, "ipv4_mapped", None) or a
    return a.is_global and not a.is_multicast


def verifier(url: str) -> str:
    """Rend le nom du site, ou refuse l'adresse."""
    p = urllib.parse.urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password or p.port not in (None, 443):
        raise Refus("adresse non permise")
    try:
        adresses = {i[4][0] for i in socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError) as e:
        raise Refus("site introuvable") from e
    if not adresses or not all(_publique(a) for a in adresses):
        raise Refus("adresse interne")
    return p.hostname.lower()


def attendre(site: str) -> None:
    """Une demande par seconde au plus vers un même site."""
    with _verrou:
        depart = max(time.monotonic(), _prochain.get(site, 0.0))
        _prochain[site] = depart + 1.0
    time.sleep(max(0.0, depart - time.monotonic()))


class _Renvois(urllib.request.HTTPRedirectHandler):
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        verifier(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _Connexion(http.client.HTTPSConnection):
    """Contrôle l'adresse où l'on est vraiment connecté : le nom a pu en changer depuis la vérification."""

    def connect(self):
        super().connect()
        if not _publique(self.sock.getpeername()[0]):
            self.close()
            raise Refus("adresse interne")


class _Https(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_Connexion, req)


# Ni mandataire ni autre protocole : seulement du https direct.
_ouvrir = urllib.request.build_opener(urllib.request.ProxyHandler({}), _Https, _Renvois).open


def lire(url: str, maximum: int = MAXIMUM, delai: float = 40, essais: int = 3, entetes: dict | None = None) -> tuple[bytes, dict]:
    """Rend (contenu, en-têtes). Refus si l'adresse est absente, fermée ou trop lourde."""
    for essai in range(1, essais + 1):
        attendre(verifier(url))
        try:
            with _ouvrir(urllib.request.Request(url, headers={"user-agent": AGENT, **(entetes or {})}), timeout=delai) as r:  # noqa: S310
                contenu = r.read(maximum + 1)
                if len(contenu) > maximum:
                    raise Refus("trop lourd")
                return contenu, {k.lower(): v for k, v in r.headers.items()}
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise Refus(f"réponse {e.code}") from e
            raison = f"réponse {e.code}"
        except (OSError, ValueError) as e:
            raison = type(e).__name__
        if essai < essais:
            time.sleep(2**essai)
    raise Refus(raison)
