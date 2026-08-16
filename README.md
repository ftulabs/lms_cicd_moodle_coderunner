# moodle-coderunner

[![jobeinabox](https://github.com/ftulabs/moodle-coderunner/actions/workflows/jobeinabox.yml/badge.svg)](https://github.com/ftulabs/moodle-coderunner/actions/workflows/jobeinabox.yml)
[![base](https://img.shields.io/badge/base-ubuntu%2024.04%20%7C%20alpine%203.21-blue)](jobe/)
[![languages](https://img.shields.io/badge/languages-C%20%7C%20C%2B%2B%20%7C%20Java%20%7C%20Python%203%20%7C%20SQL-informational)](jobe/README.md#language-set)
[![ingress](https://img.shields.io/badge/ingress-Cloudflare%20Tunnel-orange)](jobe/README.md#cloudflare-tunnel)

Deployment for a Moodle CodeRunner setup: a Jobe execution sandbox on Docker
Swarm, two Moodle plugins, and the scripts used to run courses on it.

## Topology

    ftds.online, www.ftds.online  -> Cloudflare Tunnel -> Moodle VM (Apache)
    jobe.ftds.online              -> Cloudflare Tunnel -> HAProxy -> Jobe x N

Two tunnels, deliberately. The Moodle hostnames are served by a tunnel on the
VM host; `jobe.ftds.online` is served by the `coderunner_tunnel` swarm service,
because only a task on the overlay network can resolve `lb` by name. Exactly one
client may claim a hostname — a second one is a routing conflict.

Nothing listens on a public port. Both tunnels dial out.

Moodle reaches Jobe over the LAN, not through Cloudflare: the load balancer
publishes a host port on the node running Moodle, so exam code execution never
leaves the site.

## Components

- **Jobe** — sandboxed compile-and-run, one uid per submission. Global service,
  one task per eligible node, plus pinned replicas so the pool never empties
  when lab machines reboot. See `jobe/README.md`.
- **HAProxy** — load balancer, sticky on `X-CodeRunner-Job-Id`.
- **`webservice_mcp`** — third-party Moodle plugin exposing web services over
  JSON-RPC 2.0.
- **`local_moopsext`** — custom plugin: `clone_course`, `list_activities`,
  `shift_dates`, `set_timeline`, `import_quiz_xml`, `enroll_users`,
  `generate_groups`, `broadcast_announcement`.

## SQL questions

The dominant question type. Students write T-SQL or MySQL; the prototype
template transpiles to SQLite with `sqlglot` and executes against a database
file attached to the question. There is no SQL server.

`adventureworks/` holds the sample database, its schema docs, the quiz XML, and
the converter used to build the `.db` from a `.bak`.

## Layout

    jobe/                 image build, load balancer + tunnel config, tests
    adventureworks/       sample database, schema, quiz XML
    scripts/              course clone, grade export, bulk regrade
    docker-compose.yml    swarm stack
    .github/workflows/    build, test and publish the jobeinabox image

## Deploy

    export REGISTRY=<your-registry>
    docker build -f jobe/Dockerfile.ubuntu -t $REGISTRY/jobeinabox:latest jobe/
    docker push $REGISTRY/jobeinabox:latest
    docker stack deploy -c docker-compose.yml coderunner

Prerequisites are listed at the top of `docker-compose.yml`; the node running
Moodle needs the `coderunner.lb` label or the load balancer will not schedule.

CI builds the image on every push and publishes it. Mirror it into a registry on
the same network as the swarm — grading should not depend on reaching the
internet.
