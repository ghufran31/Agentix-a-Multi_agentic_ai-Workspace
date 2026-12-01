
import { useRef } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import {
  Float,
  Environment,
  Sparkles,
  ContactShadows
} from "@react-three/drei"

function EmployeeAvatar() {
  const group = useRef()
  const ring1 = useRef()
  const ring2 = useRef()

  useFrame((state, delta) => {
    group.current.rotation.y = Math.sin(state.clock.elapsedTime * 0.4) * 0.2
    ring1.current.rotation.z += delta * 0.35
    ring2.current.rotation.x += delta * 0.25
  })

  return (
    <group ref={group}>
      <mesh position={[0, 0.35, 0]}>
        <capsuleGeometry args={[0.48, 0.85, 8, 24]} />
        <meshPhysicalMaterial
          color="#172b45"
          metalness={0.65}
          roughness={0.25}
          clearcoat={1}
        />
      </mesh>

      <mesh position={[0, 1.35, 0]}>
        <sphereGeometry args={[0.42, 48, 48]} />
        <meshPhysicalMaterial
          color="#b8dfff"
          metalness={0.35}
          roughness={0.22}
          clearcoat={1}
        />
      </mesh>

      <mesh position={[0, 1.38, 0.36]}>
        <boxGeometry args={[0.48, 0.09, 0.08]} />
        <meshStandardMaterial
          color="#38bdf8"
          emissive="#0ea5e9"
          emissiveIntensity={2}
        />
      </mesh>

      <mesh position={[0, 0.85, 0.43]}>
        <boxGeometry args={[0.55, 0.06, 0.05]} />
        <meshStandardMaterial
          color="#a78bfa"
          emissive="#8b5cf6"
          emissiveIntensity={2}
        />
      </mesh>

      <mesh position={[-0.72, 0.35, 0]}>
        <capsuleGeometry args={[0.13, 0.55, 6, 12]} />
        <meshStandardMaterial color="#294969" metalness={0.6} />
      </mesh>

      <mesh position={[0.72, 0.35, 0]}>
        <capsuleGeometry args={[0.13, 0.55, 6, 12]} />
        <meshStandardMaterial color="#294969" metalness={0.6} />
      </mesh>

      <mesh ref={ring1} rotation={[1.2, 0.2, 0]}>
        <torusGeometry args={[1.35, 0.018, 16, 120]} />
        <meshStandardMaterial
          color="#38bdf8"
          emissive="#0ea5e9"
          emissiveIntensity={2}
        />
      </mesh>

      <mesh ref={ring2} rotation={[1.4, 0.8, 0]}>
        <torusGeometry args={[1.65, 0.012, 16, 120]} />
        <meshStandardMaterial
          color="#a78bfa"
          emissive="#8b5cf6"
          emissiveIntensity={2}
        />
      </mesh>

      <mesh position={[0, -0.65, 0]}>
        <cylinderGeometry args={[0.7, 0.9, 0.16, 48]} />
        <meshStandardMaterial
          color="#172b45"
          metalness={0.9}
          roughness={0.2}
        />
      </mesh>
    </group>
  )
}

function Scene() {
  return (
    <>
      <ambientLight intensity={0.8} />
      <directionalLight position={[4, 5, 5]} intensity={2.5} />
      <pointLight position={[-3, 2, 3]} intensity={20} color="#38bdf8" />
      <pointLight position={[3, -1, -3]} intensity={15} color="#8b5cf6" />

      <Float speed={1.5} rotationIntensity={0.12} floatIntensity={0.35}>
        <EmployeeAvatar />
      </Float>

      <Sparkles
        count={110}
        scale={5}
        size={2}
        speed={0.4}
        color="#7dd3fc"
        opacity={0.8}
      />

      <ContactShadows
        position={[0, -0.85, 0]}
        opacity={0.35}
        scale={5}
        blur={2}
      />

      <Environment preset="city" />
    </>
  )
}

export function Employees3D() {
  return (
    <div className="w-full h-full">
      <Canvas
        camera={{ position: [0, 1, 5], fov: 42 }}
        gl={{ alpha: true, antialias: true }}
      >
        <Scene />
      </Canvas>
    </div>
  )
}

export default Employees3D
