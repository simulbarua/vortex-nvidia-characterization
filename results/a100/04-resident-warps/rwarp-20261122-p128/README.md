# Superseded first attempt of the resident-warp sweep (22 Nov 2026)

Same sweep as `../rwarp-20261122/`, but with 128 chain elements per warp (each warp's chain 16 KB
after the previous one). On GPGPU-Sim the warps then hit the same L1 set at every step (256 sets x
128 B, linear set index), stalled on LINE_ALLOC_FAIL (about 70,000 at 64 warps) and the time grew within a
wave, hiding the residency steps. Vortex gave the same steps as the final run. Kept only as a
record of the effect; use `../rwarp-20261122/`. Note: `env/kernel.cl` and `env/main.cc` here are
the versions before the per-warp default changed to 131.
