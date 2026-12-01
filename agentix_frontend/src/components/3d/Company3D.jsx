
import { useRef } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import {
  Float,
  Environment,
  Sparkles,
  MeshDistortMaterial
} from "@react-three/drei"

function Building() {
  const group = useRef()
  const ring1 = useRef()
  const ring2 = useRef()

  useFrame((state, delta) => {
    group.current.rotation.y += delta * 0.1
    ring1.current.rotation.z += delta * 0.18
    ring2.current.rotation.x -= delta * 0.12
  })

  return (
    <group ref={group}>
      <mesh position={[0, 0.8, 0]}>
        <boxGeometry args={[1.5, 2.4, 1.1]} />
        <meshPhysicalMaterial
          color="#101a2b"
          metalness={0.85}
          roughness={0.2}
          clearcoat={1}
        />
      </mesh>

      <mesh position={[0, 2.05, 0]}>
        <boxGeometry args={[1.3, 0.12, 1]} />
        <meshStandardMaterial
          color="#8be9ff"
          emissive="#38bdf8"
          emissiveIntensity={1.5}
        />
      </mesh>

      {Array.from({ length: 6 }).map((_, i) => (
        <mesh key={i} position={[0, 0.05 + i * 0.38, 0.56]}>
          <boxGeometry args={[1.12, 0.035, 0.025]} />
          <meshStandardMaterial
            color="#7dd3fc"
            emissive="#38bdf8"
            emissiveIntensity={2}
          />
        </mesh>
      ))}

      {Array.from({ length: 4 }).map((_, i) => (
        <mesh key={i} position={[0.76, 0.15 + i * 0.45, 0]}>
          <boxGeometry args={[0.025, 0.22, 0.8]} />
          <meshStandardMaterial
            color="#a78bfa"
            emissive="#8b5cf6"
            emissiveIntensity={1.2}
          />
        </mesh>
      ))}

      <mesh position={[0, -0.5, 0]}>
        <boxGeometry args={[2.1, 0.13, 1.7]} />
        <meshStandardMaterial
          color="#26364d"
          metalness={0.9}
          roughness={0.25}
        />
      </mesh>

      <mesh ref={ring1} rotation={[Math.PI / 2.5, 0.2, 0]}>
        <torusGeometry args={[2, 0.025, 16, 120]} />
        <meshStandardMaterial
          color="#38bdf8"
          emissive="#0ea5e9"
          emissiveIntensity={2}
        />
      </mesh>

      <mesh ref={ring2} rotation={[Math.PI / 2.2, 0.7, 0]}>
        <torusGeometry args={[2.35, 0.015, 16, 120]} />
        <meshStandardMaterial
          color="#a78bfa"
          emissive="#8b5cf6"
          emissiveIntensity={1.5}
        />
      </mesh>

      <mesh position={[0, -0.58, 0]}>
        <cylinderGeometry args={[0.65, 0.85, 0.12, 6]} />
        <meshStandardMaterial
          color="#38bdf8"
          metalness={0.8}
          roughness={0.2}
          emissive="#0284c7"
          emissiveIntensity={0.5}
        />
      </mesh>
    </group>
  )
}

function Scene() {
  return (
    <>
      <ambientLight intensity={0.7} />
      <directionalLight position={[4, 5, 5]} intensity={2.5} />
      <pointLight position={[-4, 2, 3]} intensity={18} color="#38bdf8" />
      <pointLight position={[3, -1, -3]} intensity={12} color="#8b5cf6" />

      <Float speed={1.3} rotationIntensity={0.12} floatIntensity={0.3}>
        <Building />
      </Float>

      <Sparkles
        count={90}
        scale={6}
        size={2}
        speed={0.35}
        color="#7dd3fc"
        opacity={0.7}
      />

      <Environment preset="city" />
    </>
  )
}

export function Company3D() {
  return (
    <div className="w-full h-full">
      <Canvas
        camera={{ position: [4, 2.5, 5], fov: 40 }}
        gl={{ alpha: true, antialias: true }}
      >
        <Scene />
      </Canvas>
    </div>
  )
}
