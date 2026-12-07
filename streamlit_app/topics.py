"""Starter trees that work with no AI at all (same content as src/app/topics.ts)."""
import itertools
import time

_seq = itertools.count()


def new_id() -> str:
    return f"t{int(time.time() * 1000):x}{next(_seq):x}"


SEEDS = [
    ("The ocean", "The connected body of salt water covering about 71% of Earth.", [
        ("Ocean zones", "How light, pressure and life change as you go deeper.", [
            ("Sunlight zone", "Top 200 m, where photosynthesis drives most ocean life."),
            ("Twilight zone", "200–1,000 m of dim blue light and daily animal migrations."),
            ("Midnight zone", "Total darkness where many animals make their own light."),
            ("Hadal trenches", "The deepest places on Earth, below 6,000 m."),
        ]),
        ("Currents and tides", "The forces that keep seawater constantly on the move.", [
            ("Gulf Stream", "A warm current that shapes Western Europe’s climate."),
            ("Thermohaline circulation", "The slow, global conveyor driven by heat and salt."),
            ("Tides", "Twice-daily rises and falls pulled by the Moon and Sun."),
        ]),
        ("Marine life", "From plankton to blue whales, and how they depend on each other.", [
            ("Plankton", "Drifting organisms that produce much of the world’s oxygen."),
            ("Coral reefs", "Animal-built structures that shelter a quarter of marine species."),
            ("Deep-sea creatures", "Anglerfish, giant squid and other life adapted to extremes."),
        ]),
        ("Ocean and climate", "How the sea stores heat and carbon, and what is changing.", [
            ("Ocean warming", "The sea absorbs most of the extra heat from greenhouse gases."),
            ("Acidification", "Absorbed CO₂ lowers pH and weakens shells and corals."),
            ("Sea-level rise", "Melting ice and expanding water push coastlines inland."),
        ]),
    ]),
    ("Kubernetes", "An open-source system for running containers at scale.", [
        ("Workloads", "The objects that describe what should run.", [
            ("Pods", "The smallest deployable unit: one or more containers together."),
            ("Deployments", "Declarative rollouts and rollbacks of stateless apps."),
            ("StatefulSets", "Stable identity and storage for databases and queues."),
            ("Jobs and CronJobs", "Run-to-completion and scheduled tasks."),
        ]),
        ("Networking", "How pods find and talk to each other and the outside world.", [
            ("Services", "Stable virtual IPs and DNS names in front of pods."),
            ("Ingress and Gateway API", "HTTP routing from outside the cluster."),
            ("Network policies", "Firewall rules between pods and namespaces."),
        ]),
        ("Control plane", "The brain that stores state and reconciles it.", [
            ("API server", "The front door every kubectl command goes through."),
            ("etcd", "The key-value store holding all cluster state."),
            ("Scheduler", "Decides which node each new pod should run on."),
            ("Controllers", "Loops that keep actual state matching desired state."),
        ]),
        ("Storage", "Keeping data alive when pods come and go.", [
            ("Persistent volumes", "Cluster storage resources with their own lifecycle."),
            ("Storage classes", "Dynamic provisioning of disks on demand."),
            ("ConfigMaps and Secrets", "Injecting configuration and credentials into pods."),
        ]),
    ]),
    ("Coffee", "A brewed drink from roasted seeds of the Coffea plant.", [
        ("Origins", "Where coffee grows and how place shapes flavour.", [
            ("Ethiopia", "Coffee’s birthplace, known for floral, fruity beans."),
            ("Colombia", "High-altitude farms producing balanced, sweet cups."),
            ("Indonesia", "Earthy, full-bodied beans from Sumatra and Java."),
        ]),
        ("Roasting", "How heat turns green seeds into aromatic beans.", [
            ("Light roast", "Bright and acidic, keeping the bean’s origin character."),
            ("Dark roast", "Bold, smoky and bitter, with roast flavours dominant."),
            ("Maillard reaction", "The browning chemistry that creates hundreds of aromas."),
        ]),
        ("Brewing methods", "Different ways to extract flavour into water.", [
            ("Espresso", "Hot water forced through fine grounds under pressure."),
            ("Pour-over", "A slow, controlled pour for a clean, clear cup."),
            ("Cold brew", "Long steeping in cold water for a smooth, low-acid drink."),
        ]),
    ]),
]


def _grow(seed) -> dict:
    title, blurb, *rest = seed
    node = {"id": new_id(), "title": title, "blurb": blurb, "children": []}
    if rest:
        node["children"] = [_grow(s) for s in rest[0]]
    return node


def starter_maps() -> list[dict]:
    return [_grow(s) for s in SEEDS]
