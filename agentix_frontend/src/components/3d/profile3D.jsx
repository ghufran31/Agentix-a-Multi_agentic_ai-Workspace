
import { useRef, Suspense } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import { Float, ContactShadows } from "@react-three/drei"

function HumanDeveloper() {
  const head = useRef()
  const leftArm = useRef()
  const rightArm = useRef()
  const body = useRef()

  useFrame((state) => {
    const t = state.clock.elapsedTime

    if (head.current) {
      head.current.rotation.x = 0.12 + Math.sin(t * 1.2) * 0.12
      head.current.rotation.y = Math.sin(t * 0.65) * 0.1
    }

    if (body.current) {
      body.current.position.y = 0.45 + Math.sin(t * 1.5) * 0.018
    }

    if (leftArm.current) {
      leftArm.current.rotation.x = Math.sin(t * 9) * 0.12
      leftArm.current.rotation.z = Math.sin(t * 8) * 0.06
    }

    if (rightArm.current) {
      rightArm.current.rotation.x = Math.sin(t * 9 + 1) * 0.12
      rightArm.current.rotation.z = Math.sin(t * 8 + 1) * 0.06
    }
  })

  return (
    <group position={[0, -0.7, 0]}>

      <mesh position={[0, 0.12, 0.1]}>
        <cylinderGeometry args={[0.42, 0.5, 0.18, 32]} />
        <meshStandardMaterial color="#334155" roughness={0.7} />
      </mesh>

      <mesh position={[0, 0.65, -0.12]}>
        <capsuleGeometry args={[0.4, 0.5, 8, 24]} />
        <meshStandardMaterial color="#3730a3" roughness={0.8} />
      </mesh>

      <group ref={body} position={[0, 0.45, 0]}>

        <mesh position={[0, 0.05, -0.12]}>
          <capsuleGeometry args={[0.43, 0.55, 8, 24]} />
          <meshStandardMaterial color="#3730a3" roughness={0.8} />
        </mesh>

        <mesh position={[0, 0.48, -0.08]}>
          <cylinderGeometry args={[0.15, 0.17, 0.24, 24]} />
          <meshStandardMaterial color="#c68660" roughness={0.8} />
        </mesh>

        <group ref={head} position={[0, 1.15, -0.02]}>

          <mesh>
            <sphereGeometry args={[0.43, 40, 40]} />
            <meshStandardMaterial color="#dca17c" roughness={0.8} />
          </mesh>

          <mesh position={[0, 0.24, -0.02]}>
            <sphereGeometry args={[0.445, 40, 32, 0, Math.PI * 2, 0, Math.PI / 2]} />
            <meshStandardMaterial color="#38251e" roughness={0.9} />
          </mesh>

          <mesh position={[-0.32, 0.12, 0.08]}>
            <sphereGeometry args={[0.14, 24, 24]} />
            <meshStandardMaterial color="#38251e" roughness={0.9} />
          </mesh>

          <mesh position={[0.32, 0.12, 0.08]}>
            <sphereGeometry args={[0.14, 24, 24]} />
            <meshStandardMaterial color="#38251e" roughness={0.9} />
          </mesh>

          <mesh position={[-0.16, 0.02, 0.38]}>
            <sphereGeometry args={[0.045, 20, 20]} />
            <meshStandardMaterial color="#211915" />
          </mesh>

          <mesh position={[0.16, 0.02, 0.38]}>
            <sphereGeometry args={[0.045, 20, 20]} />
            <meshStandardMaterial color="#211915" />
          </mesh>

          <mesh position={[0, -0.09, 0.41]}>
            <sphereGeometry args={[0.055, 20, 20]} />
            <meshStandardMaterial color="#c68660" />
          </mesh>

          <mesh position={[0, -0.2, 0.37]} rotation={[0, 0, 0]}>
            <torusGeometry args={[0.075, 0.012, 8, 24, Math.PI]} />
            <meshStandardMaterial color="#7c3f35" />
          </mesh>

          <mesh position={[-0.44, -0.02, 0]}>
            <sphereGeometry args={[0.09, 20, 20]} />
            <meshStandardMaterial color="#dca17c" />
          </mesh>

          <mesh position={[0.44, -0.02, 0]}>
            <sphereGeometry args={[0.09, 20, 20]} />
            <meshStandardMaterial color="#dca17c" />
          </mesh>

        </group>

      </group>

      <group ref={leftArm} position={[-0.38, 0.95, 0.05]}>

        <mesh position={[-0.04, -0.18, 0.22]} rotation={[-0.8, 0, -0.12]}>
          <capsuleGeometry args={[0.13, 0.4, 8, 20]} />
          <meshStandardMaterial color="#4338ca" />
        </mesh>

        <mesh position={[-0.1, -0.43, 0.52]}>
          <capsuleGeometry args={[0.085, 0.32, 8, 16]} />
          <meshStandardMaterial color="#dca17c" />
        </mesh>

        <mesh position={[-0.1, -0.55, 0.65]}>
          <sphereGeometry args={[0.1, 20, 20]} />
          <meshStandardMaterial color="#dca17c" />
        </mesh>

      </group>

      <group ref={rightArm} position={[0.38, 0.95, 0.05]}>

        <mesh position={[0.04, -0.18, 0.22]} rotation={[-0.8, 0, 0.12]}>
          <capsuleGeometry args={[0.13, 0.4, 8, 20]} />
          <meshStandardMaterial color="#4338ca" />
        </mesh>

        <mesh position={[0.1, -0.43, 0.52]}>
          <capsuleGeometry args={[0.085, 0.32, 8, 16]} />
          <meshStandardMaterial color="#dca17c" />
        </mesh>

        <mesh position={[0.1, -0.55, 0.65]}>
          <sphereGeometry args={[0.1, 20, 20]} />
          <meshStandardMaterial color="#dca17c" />
        </mesh>

      </group>

      <group position={[0, 0.12, 1.02]}>

        <mesh position={[0, 0.55, -0.12]}>
          <boxGeometry args={[1.35, 0.88, 0.07]} />
          <meshStandardMaterial color="#334155" metalness={0.8} roughness={0.25} />
        </mesh>

        <mesh position={[0, 0.55, -0.075]}>
          <boxGeometry args={[1.22, 0.74, 0.015]} />
          <meshBasicMaterial color="#111827" />
        </mesh>

        <mesh position={[0, 0.75, -0.06]}>
          <planeGeometry args={[0.7, 0.025]} />
          <meshBasicMaterial color="#818cf8" />
        </mesh>

        <mesh position={[-0.1, 0.63, -0.06]}>
          <planeGeometry args={[0.85, 0.02]} />
          <meshBasicMaterial color="#22d3ee" />
        </mesh>

        <mesh position={[0.05, 0.51, -0.06]}>
          <planeGeometry args={[0.6, 0.02]} />
          <meshBasicMaterial color="#818cf8" />
        </mesh>

        <mesh position={[0, 0.04, 0.28]}>
          <boxGeometry args={[1.55, 0.08, 0.85]} />
          <meshStandardMaterial color="#64748b" metalness={0.7} roughness={0.3} />
        </mesh>

        <mesh position={[0, 0.09, 0.3]}>
          <boxGeometry args={[1.35, 0.015, 0.55]} />
          <meshStandardMaterial color="#1e293b" />
        </mesh>

        <mesh position={[0, 0.1, 0.55]}>
          <boxGeometry args={[0.3, 0.012, 0.13]} />
          <meshStandardMaterial color="#94a3b8" />
        </mesh>

      </group>

    </group>
  )
}

function Profile3D() {
  return (
    <div className="relative h-[320px] w-full md:h-[390px]">

      <Canvas
        camera={{ position: [0, 1.15, 6], fov: 38 }}
        dpr={[1, 1.5]}
        gl={{ alpha: true, antialias: true }}
      >

        <ambientLight intensity={1.5} />
        <directionalLight position={[3, 5, 5]} intensity={2.5} />
        <pointLight position={[-3, 2, 3]} color="#818cf8" intensity={2} />

        <Suspense fallback={null}>
          <Float speed={1.2} rotationIntensity={0.025} floatIntensity={0.08}>
            <HumanDeveloper />
          </Float>
        </Suspense>

        <ContactShadows
          position={[0, -0.65, 0]}
          opacity={0.25}
          scale={4}
          blur={2}
        />

      </Canvas>

      <div className="absolute bottom-1 left-1/2 -translate-x-1/2">
        <div className="flex items-center gap-2 whitespace-nowrap rounded-full border border-indigo-500/20 bg-indigo-500/10 px-4 py-2 text-xs font-semibold text-indigo-500 backdrop-blur-xl">
          <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-500" />
          Working on Agentix
        </div>
      </div>

    </div>
  )
}

export { Profile3D }
