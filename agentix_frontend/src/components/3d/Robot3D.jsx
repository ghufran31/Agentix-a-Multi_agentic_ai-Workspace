import { useRef, Suspense } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import { Float, Environment, ContactShadows, MeshDistortMaterial } from "@react-three/drei"
import * as THREE from "three"

// 1. The Head/Body (Core)
function RobotCore() {
  const meshRef = useRef()

  useFrame((state) => {
    const t = state.clock.getElapsedTime()
    // Bobbing up and down
    meshRef.current.position.y = Math.sin(t * 1.5) * 0.1
    // Slight rotation
    meshRef.current.rotation.y = Math.sin(t * 0.5) * 0.2
    meshRef.current.rotation.z = Math.cos(t * 0.5) * 0.1
  })

  return (
    <group ref={meshRef}>
      {/* Main Body (Rounded Box) */}
      <mesh castShadow receiveShadow>
        <boxGeometry args={[2.2, 2.5, 2.2]} />
        <meshStandardMaterial color="#4f46e5" metalness={0.8} roughness={0.2} />
      </mesh>

      {/* Face Screen */}
      <mesh position={[0, 0.3, 1.11]} castShadow>
        <boxGeometry args={[1.6, 1.2, 0.1]} />
        <meshStandardMaterial color="#0f172a" metalness={0.9} roughness={0.1} />
      </mesh>

      {/* Glowing Eyes */}
      <mesh position={[-0.4, 0.4, 1.17]}>
        <sphereGeometry args={[0.12, 32, 32]} />
        <meshStandardMaterial emissive="#818cf8" emissiveIntensity={2} color="#c4b5fd" />
      </mesh>
      <mesh position={[0.4, 0.4, 1.17]}>
        <sphereGeometry args={[0.12, 32, 32]} />
        <meshStandardMaterial emissive="#818cf8" emissiveIntensity={2} color="#c4b5fd" />
      </mesh>

      {/* Chest Core (Glowing) */}
      <mesh position={[0, -0.6, 1.15]}>
        <cylinderGeometry args={[0.3, 0.3, 0.1, 32]} rotation={[Math.PI / 2, 0, 0]} />
        <meshStandardMaterial emissive="#8b5cf6" emissiveIntensity={3} color="#a78bfa" />
      </mesh>

      {/* Antenna */}
      <mesh position={[0, 1.5, 0]}>
        <cylinderGeometry args={[0.05, 0.05, 0.6]} />
        <meshStandardMaterial color="#94a3b8" metalness={0.9} roughness={0.1} />
      </mesh>
      <mesh position={[0, 1.85, 0]}>
        <sphereGeometry args={[0.15, 32, 32]} />
        <meshStandardMaterial emissive="#c4b5fd" emissiveIntensity={2} color="#fff" />
      </mesh>

      {/* Arms */}
      <mesh position={[-1.3, 0.2, 0]} castShadow>
        <capsuleGeometry args={[0.3, 1.2, 4, 16]} />
        <meshStandardMaterial color="#3730a3" metalness={0.7} roughness={0.3} />
      </mesh>
      <mesh position={[1.3, 0.2, 0]} castShadow>
        <capsuleGeometry args={[0.3, 1.2, 4, 16]} />
        <meshStandardMaterial color="#3730a3" metalness={0.7} roughness={0.3} />
      </mesh>
    </group>
  )
}

// 2. Orbiting Rings
function OrbitRing({ radius, speed, color, tilt }) {
  const ringRef = useRef()

  useFrame((state) => {
    const t = state.clock.getElapsedTime()
    ringRef.current.rotation.z = t * speed
    ringRef.current.rotation.x = tilt + Math.sin(t * speed * 0.5) * 0.1
  })

  return (
    <mesh ref={ringRef}>
      <torusGeometry args={[radius, 0.02, 16, 100]} />
      <meshStandardMaterial emissive={color} emissiveIntensity={1.5} color={color} />
    </mesh>
  )
}

// 3. Floating Particles
function Particles() {
  const groupRef = useRef()

  useFrame((state) => {
    const t = state.clock.getElapsedTime()
    groupRef.current.rotation.y = t * 0.05
  })

  return (
    <group ref={groupRef}>
      {[...Array(30)].map((_, i) => {
        const angle = (i / 30) * Math.PI * 2
        const radius = 3 + Math.random() * 2
        const y = (Math.random() - 0.5) * 4
        return (
          <mesh
            key={i}
            position={[Math.cos(angle) * radius, y, Math.sin(angle) * radius]}
          >
            <sphereGeometry args={[0.03, 8, 8]} />
            <meshStandardMaterial emissive="#818cf8" emissiveIntensity={2} />
          </mesh>
        )
      })}
    </group>
  )
}

// 4. Main 3D Scene
function Scene() {
  return (
    <>
      <ambientLight intensity={0.3} />
      <directionalLight position={[10, 10, 5]} intensity={1} castShadow />
      <pointLight position={[-10, -10, -5]} intensity={0.5} color="#8b5cf6" />
      <pointLight position={[5, 5, 5]} intensity={1} color="#6366f1" />

      <Float speed={2} rotationIntensity={0.5} floatIntensity={0.5}>
        <RobotCore />
      </Float>

      <OrbitRing radius={3.5} speed={0.3} color="#6366f1" tilt={Math.PI / 2.5} />
      <OrbitRing radius={4.2} speed={-0.2} color="#8b5cf6" tilt={Math.PI / 1.8} />
      <OrbitRing radius={5} speed={0.15} color="#4f46e5" tilt={Math.PI / 3} />

      <Particles />

      <ContactShadows position={[0, -3, 0]} opacity={0.5} scale={15} blur={2} far={4} color="#000" />
      <Environment preset="city" />
    </>
  )
}

// 5. Exported Canvas Component
export function Robot3D() {
  return (
    <div className="w-full h-full absolute inset-0 cursor-grab active:cursor-grabbing">
      <Canvas
        camera={{ position: [0, 0, 10], fov: 45 }}
        dpr={[1, 2]}
        gl={{ antialias: true, alpha: true }}
      >
        <Suspense fallback={null}>
          <Scene />
        </Suspense>
      </Canvas>
    </div>
  )
}
