import { useRef, Suspense, useMemo } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import { Points, PointMaterial } from "@react-three/drei"
import * as THREE from "three"

function Particles({ count = 3000 }) {
  const points = useRef()

  // Create particle positions in a rough head/body shape
  const positions = useMemo(() => {
    const p = new Float32Array(count * 3)
    for (let i = 0; i < count; i++) {
      // Sphere shape but slightly compressed to look like a head
      const theta = Math.random() * Math.PI * 2
      const phi = Math.acos(Math.random() * 2 - 1)
      const r = 1.2 + Math.random() * 0.2 // slight thickness

      const x = r * Math.sin(phi) * Math.cos(theta)
      const y = r * Math.sin(phi) * Math.sin(theta) * 1.2 // taller
      const z = r * Math.cos(phi) * 0.8 // flatter

      p[i * 3] = x
      p[i * 3 + 1] = y
      p[i * 3 + 2] = z
    }
    return p
  }, [count])

  useFrame((state) => {
    const t = state.clock.getElapsedTime()
    points.current.rotation.y = t * 0.1
    points.current.rotation.x = Math.sin(t * 0.5) * 0.1
  })

  return (
    <Points ref={points} positions={positions} stride={3} frustumCulled={false}>
      <PointMaterial
        transparent
        color="#00ffff"
        size={0.015}
        sizeAttenuation={true}
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </Points>
  )
}

export function ParticleHead3D() {
  return (
    <div className="w-full h-full absolute inset-0 flex items-center justify-center">
      <Canvas camera={{ position: [0, 0, 3], fov: 50 }} dpr={[1, 2]}>
        <Suspense fallback={null}>
          <ambientLight intensity={0.5} />
          <Particles count={5000} />
        </Suspense>
      </Canvas>
    </div>
  )
}
