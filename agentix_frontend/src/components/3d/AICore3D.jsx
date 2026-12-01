
import { Canvas, useFrame } from "@react-three/fiber"
import {
  Float,
  Sparkles,
  MeshDistortMaterial
} from "@react-three/drei"
import { useRef } from "react"

function Satellite({ position, color = "#67e8f9", scale = 1 }) {
  return (
    <group position={position} scale={scale}>
      <mesh>
        <sphereGeometry args={[0.075, 24, 24]} />
        <meshStandardMaterial
          color={color}
          emissive={color}
          emissiveIntensity={1.8}
          metalness={0.7}
          roughness={0.2}
        />
      </mesh>

      <mesh scale={1.8}>
        <sphereGeometry args={[0.075, 20, 20]} />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.12}
        />
      </mesh>
    </group>
  )
}

function Core() {
  const core = useRef()
  const ring1 = useRef()
  const ring2 = useRef()
  const ring3 = useRef()
  const nodes = useRef()

  useFrame((state, delta) => {
    const time = state.clock.elapsedTime

    if (core.current) {
      core.current.rotation.y += delta * 0.22
      core.current.rotation.x += delta * 0.12
      core.current.scale.setScalar(1 + Math.sin(time * 1.2) * 0.025)
    }

    if (ring1.current) {
      ring1.current.rotation.z += delta * 0.18
    }

    if (ring2.current) {
      ring2.current.rotation.y -= delta * 0.14
    }

    if (ring3.current) {
      ring3.current.rotation.x += delta * 0.12
    }

    if (nodes.current) {
      nodes.current.rotation.y += delta * 0.08
    }
  })

  return (
    <Float speed={1.3} rotationIntensity={0.12} floatIntensity={0.22}>
      <group>

        <mesh ref={core}>
          <icosahedronGeometry args={[0.82, 5]} />
          <MeshDistortMaterial
            color="#818cf8"
            emissive="#4f46e5"
            emissiveIntensity={0.9}
            roughness={0.2}
            metalness={0.75}
            distort={0.18}
            speed={1.5}
          />
        </mesh>

        <mesh scale={1.04}>
          <sphereGeometry args={[0.82, 48, 48]} />
          <meshBasicMaterial
            color="#a5b4fc"
            transparent
            opacity={0.07}
          />
        </mesh>

        <mesh ref={ring1} rotation={[1.15, 0.2, 0.2]}>
          <torusGeometry args={[1.3, 0.012, 16, 160]} />
          <meshBasicMaterial color="#818cf8" />
        </mesh>

        <mesh ref={ring2} rotation={[0.4, 1.1, 0.5]}>
          <torusGeometry args={[1.55, 0.009, 16, 160]} />
          <meshBasicMaterial
            color="#67e8f9"
            transparent
            opacity={0.85}
          />
        </mesh>

        <mesh ref={ring3} rotation={[1.5, 0.3, 1]}>
          <torusGeometry args={[1.78, 0.006, 16, 160]} />
          <meshBasicMaterial
            color="#a78bfa"
            transparent
            opacity={0.65}
          />
        </mesh>

        <group ref={nodes}>
          <Satellite position={[1.3, 0, 0]} color="#67e8f9" />
          <Satellite position={[-1.3, 0, 0]} color="#a78bfa" />
          <Satellite position={[0, 1.55, 0]} color="#818cf8" scale={0.85} />
          <Satellite position={[0, -1.55, 0]} color="#22d3ee" scale={0.85} />
        </group>

        <pointLight
          position={[2, 2, 2]}
          color="#818cf8"
          intensity={9}
        />

        <pointLight
          position={[-2, -1, 2]}
          color="#22d3ee"
          intensity={5}
        />

        <pointLight
          position={[0, 0, -2]}
          color="#6366f1"
          intensity={4}
        />

      </group>
    </Float>
  )
}

function AICore3D() {
  return (
    <div className="h-full w-full">
     <Canvas
  camera={{ position: [0, 0, 4.3], fov: 42 }}
  dpr={[1, 1.5]}
  gl={{ alpha: true, antialias: true }}
>
        <ambientLight intensity={1.4} />

        <Core />

        <Sparkles
          count={45}
          scale={4.5}
          size={1.8}
          speed={0.25}
          opacity={0.55}
          color="#a5b4fc"
        />
      </Canvas>
    </div>
  )
}

export { AICore3D }
