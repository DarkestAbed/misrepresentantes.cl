// Railway infrastructure for Mis Representantes.
// Design: docs/diseno-servicio-railway.md
//
// One stateless web service. Code reaches Railway with `railway up` from a
// checkout (no GitHub source), the database ships inside the image.
//
//   railway config plan     # preview
//   railway config apply    # apply settings
//   railway up --service web --ci   # build and deploy the current checkout
import { defineRailway, preserve, project, service } from "railway/iac";

export default defineRailway(() => {
  const web = service("web", {
    build: {
      builder: "DOCKERFILE",
      dockerfilePath: "Dockerfile.prod",
    },
    deploy: {
      healthcheckPath: "/health",
      healthcheckTimeout: 60,
      // Zero-downtime deploys: the old deployment keeps serving while the new
      // one starts, then gets time to finish in-flight requests.
      overlapSeconds: 20,
      drainingSeconds: 30,
      restartPolicyType: "ON_FAILURE",
      restartPolicyMaxRetries: 10,
    },
    replicas: 1,
    domains: ["misrepresentantes.politech.lat"],
    env: {
      ENV: "production",
      PORT: "8000",
      RATE_LIMIT_PER_MINUTE: "30",
      // Railway's edge sets X-Real-IP to the client address on every request.
      // X-Forwarded-For is passed through from the client and can be spoofed.
      CLIENT_IP_HEADER: "X-Real-IP",
      // Hosts the app answers for; anything else gets "Invalid host header".
      // healthcheck.railway.app is the Host of Railway's deploy healthcheck.
      ALLOWED_HOSTS:
        "misrepresentantes.politech.lat,*.up.railway.app,healthcheck.railway.app",
      // Set once with `railway variable set` (never committed). Do NOT use
      // ctx.randomString(): it is a hash of the environment name and label,
      // so anyone with the source can recompute it.
      APP_SECRET: preserve(),
    },
  });

  return project("misrepresentantes", {
    resources: [web],
  });
});
