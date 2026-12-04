import { CHAIR_HEIGHT, CUPBOARDS, LOUNGE_CENTER, MEETING_CENTER, MEETING_SEATS, SOFA_HEIGHT, SOFA_SEATS } from "./officeFurnitureLayout"

const COLOR = {
  cream: "#f8f6f0", floor: "#e8d4b8", floorLine: "#d8c1a2", metal: "#303a4b",
  wall: "#b6c7cd", window: "#a7d5e6", slate: "#4e657d", white: "#fffdf7",
  navy: "#17283b", wood: "#b4865e", blue: "#84a8d3", fern: "#456e64",
}

function Box({ at, size, color, opacity = 1, emissive, shadow = true }) {
  return (
    <mesh position={at} castShadow={shadow && opacity === 1} receiveShadow={shadow}>
      <boxGeometry args={size} />
      <meshStandardMaterial color={color} transparent={opacity < 1} opacity={opacity}
        depthWrite={opacity === 1} emissive={emissive} emissiveIntensity={emissive ? 0.28 : 0} />
    </mesh>
  )
}

function Cylinder({ at, dimensions, color, rotation }) {
  return (
    <mesh position={at} rotation={rotation} castShadow receiveShadow>
      <cylinderGeometry args={dimensions} />
      <meshStandardMaterial color={color} />
    </mesh>
  )
}

function Windows() {
  return (
    <group>
      <Box at={[0, 0.29, -6.6]} size={[20, 0.58, 0.16]} color={COLOR.wall} />
      <Box at={[0, 2.86, -6.6]} size={[20, 0.16, 0.17]} color={COLOR.wall} />
      {Array.from({ length: 9 }, (_, i) => {
        const x = -9.9 + i * 2.475
        return <Box key={x} at={[x, 1.58, -6.6]} size={[0.1, 2.55, 0.15]} color={COLOR.wall} />
      })}
      <Box at={[0, 1.68, -6.61]} size={[19.8, 2.2, 0.025]} color={COLOR.window} opacity={0.25} shadow={false} />
      <Box at={[-9.93, 0.3, -1.85]} size={[0.14, 0.6, 9.4]} color={COLOR.wall} />
      <Box at={[-9.93, 1.5, -3.8]} size={[0.04, 1.8, 5.5]} color={COLOR.window} opacity={0.3} shadow={false} />
    </group>
  )
}

function GlassWall({ x, z, length, rotation = 0 }) {
  return (
    <group position={[x, 0, z]} rotation={[0, rotation, 0]}>
      <Box at={[0, 1.22, 0]} size={[length, 2.35, 0.035]} color={COLOR.window} opacity={0.23} shadow={false} />
      <Box at={[0, 0.07, 0]} size={[length, 0.14, 0.09]} color={COLOR.slate} />
      <Box at={[0, 2.4, 0]} size={[length, 0.07, 0.07]} color={COLOR.slate} />
      {[-length / 2, 0, length / 2].map(edge => (
        <Box key={edge} at={[edge, 1.20, 0]} size={[0.058, 2.4, 0.075]} color={COLOR.slate} />
      ))}
    </group>
  )
}

function Plant({ x, z, scale = 1 }) {
  return (
    <group position={[x, 0, z]} scale={scale}>
      <Cylinder at={[0, 0.21, 0]} dimensions={[0.27, 0.21, 0.42, 12]} color="#d3ad90" />
      <Cylinder at={[0, 0.54, 0]} dimensions={[0.025, 0.035, 0.62, 6]} color={COLOR.fern} />
      {Array.from({ length: 6 }, (_, i) => (
        <group key={i} rotation={[0, i * Math.PI / 3, 0]}>
          <mesh position={[0.16, 0.57 + (i % 3) * 0.17, 0]} rotation={[0, 0, -0.77]} scale={[0.11, 0.31, 0.055]} castShadow>
            <sphereGeometry args={[1, 8, 5]} />
            <meshStandardMaterial color={i % 2 ? "#65947e" : COLOR.fern} />
          </mesh>
        </group>
      ))}
    </group>
  )
}

function Chair({ at, color = COLOR.slate, turn = 0 }) {
  return (
    <group position={at} rotation={[0, turn, 0]}>
      <Cylinder at={[0, 0.06, 0]} dimensions={[0.32, 0.32, 0.08, 10]} color={COLOR.metal} />
      <Cylinder at={[0, 0.29, 0]} dimensions={[0.06, 0.06, 0.42, 8]} color={COLOR.metal} />
      <Box at={[0, CHAIR_HEIGHT - 0.07, 0]} size={[0.59, 0.14, 0.58]} color={color} />
      <Box at={[0, 0.82, -0.28]} size={[0.59, 0.57, 0.10]} color={color} />
    </group>
  )
}

function Monitor({ lit }) {
  return (
    <group position={[0, 0.9, 0.94]}>
      <Box at={[0, 0.021, 0]} size={[0.34, 0.042, 0.21]} color={COLOR.metal} />
      <Box at={[0, 0.16, 0]} size={[0.065, 0.3, 0.065]} color={COLOR.metal} />
      <Box at={[0, 0.39, 0]} size={[0.84, 0.47, 0.08]} color={COLOR.navy} />
      <Box at={[0, 0.39, -0.044]} size={[0.76, 0.39, 0.012]} color={lit ? "#4a94cf" : "#25435b"}
        emissive={lit ? "#1d75b9" : "#213c54"} shadow={false} />
      {[0, 1, 2].map(index => (
        <Box key={index} at={[-0.08, 0.47 - index * 0.074, -0.052]} size={[0.46 - index * 0.06, 0.022, 0.01]}
          color={index === 0 ? "#9de4ed" : "#65acc8"} emissive="#3c7698" shadow={false} />
      ))}
    </group>
  )
}

export function Workstation({ spot, running, reserved = false }) {
  const { x, z, turn } = spot
  const base = reserved ? "#afadab" : COLOR.cream
  return (
    <group position={[x, 0, z]} rotation={[0, turn, 0]}>
      <Box at={[0, 0.83, 0.87]} size={[1.79, 0.13, 0.82]} color={base} />
      {[-0.76, 0.76].map(offset => (
        <Box key={offset} at={[offset, 0.39, 0.87]} size={[0.12, 0.78, 0.64]} color={COLOR.wall} />
      ))}
      <Chair at={[0, 0, 0]} color={reserved ? "#a7aab0" : "#536579"} />
      {!reserved && (
        <>
          <Monitor lit={running} />
          <Box at={[0, 0.904, 0.56]} size={[0.49, 0.022, 0.155]} color="#788ca0" />
          <Box at={[0.48, 0.904, 0.62]} size={[0.14, 0.012, 0.20]} color="#a7b6c3" />
          <Cylinder at={[-0.59, 0.96, 0.81]} dimensions={[0.062, 0.05, 0.14, 10]} color="#b7c8e3" />
        </>
      )}
    </group>
  )
}

function Shelf({ x, z, turn }) {
  return (
    <group position={[x, 0, z]} rotation={[0, turn, 0]}>
      <Box at={[0, 0.86, 0.15]} size={[1.55, 1.72, 0.07]} color={COLOR.wood} />
      {[0.12, 0.62, 1.12, 1.68].map(height => (
        <Box key={height} at={[0, height, 0]} size={[1.55, 0.075, 0.41]} color={COLOR.wood} />
      ))}
      {[0.62, 1.12].flatMap(height => Array.from({ length: 6 }, (_, index) => {
        const bookHeight = 0.19 + (index % 3) * 0.06
        return <Box key={`${height}-${index}`} at={[-0.57 + index * 0.19, height + 0.04 + bookHeight / 2, -0.06]}
          size={[0.15, bookHeight, 0.24]} color={["#476d85", "#b7806e", "#ecd2a7"][index % 3]} />
      }))}
    </group>
  )
}

function Meeting() {
  return (
    <group position={[MEETING_CENTER.x, 0, MEETING_CENTER.z]}>
      <Box at={[0, 0.012, 0.15]} size={[3.8, 0.02, 3.95]} color="#9caeac" />
      <Cylinder at={[0, 0.38, 0]} dimensions={[0.20, 0.28, 0.76, 10]} color={COLOR.metal} />
      <Cylinder at={[0, 0.78, 0]} dimensions={[1.06, 1.06, 0.13, 24]} color={COLOR.wood} />
      {MEETING_SEATS.map(({ x, z, yaw }) => (
        <Chair key={yaw} at={[x - MEETING_CENTER.x, 0, z - MEETING_CENTER.z]} turn={yaw} />
      ))}
      <Box at={[0, 0.87, 0]} size={[0.38, 0.028, 0.28]} color={COLOR.cream} />
    </group>
  )
}

function Kitchen() {
  return (
    <group position={[7.5, 0, -4.45]}>
      <Box at={[0, 0.012, 0]} size={[4.15, 0.02, 3.15]} color="#a4b9bd" />
      <Box at={[0, 0.48, -1]} size={[3.46, 0.96, 0.84]} color="#839bae" />
      <Box at={[0, 0.99, -1]} size={[3.56, 0.09, 0.92]} color={COLOR.cream} />
      <Box at={[1.36, 0.55, -0.56]} size={[0.055, 0.1, 0.032]} color={COLOR.cream} />
      <Box at={[0.45, 1.20, -1]} size={[0.43, 0.36, 0.40]} color={COLOR.metal} />
      <Box at={[0.45, 1.22, -0.78]} size={[0.22, 0.08, 0.025]} color="#86afbd" />
      <Cylinder at={[-0.22, 1.115, -0.89]} dimensions={[0.084, 0.065, 0.12, 10]} color={COLOR.white} />
      <Box at={[-1.1, 1.04, -1]} size={[0.44, 0.04, 0.37]} color="#697d88" />
    </group>
  )
}

function Lounge() {
  return (
    <group position={[LOUNGE_CENTER.x, 0, LOUNGE_CENTER.z]}>
      <Box at={[0, 0.015, 0]} size={[4.18, 0.025, 3.35]} color="#aeb4c7" />
      <Box at={[0, 0.28, -0.95]} size={[2.78, 0.46, 0.89]} color="#6c839a" />
      <Box at={[0, 0.73, -1.29]} size={[2.78, 0.56, 0.26]} color="#879cae" />
      {[-1.32, 1.32].map(edge => (
        <Box key={edge} at={[edge, 0.61, -0.95]} size={[0.26, 0.34, 0.87]} color="#879cae" />
      ))}
      {SOFA_SEATS.map(({ x }) => (
        <Box key={x} at={[x - LOUNGE_CENTER.x, SOFA_HEIGHT - 0.085, -0.9]} size={[0.75, 0.17, 0.61]} color="#adc1ca" />
      ))}
      <Cylinder at={[0, 0.18, 0.37]} dimensions={[0.67, 0.55, 0.36, 20]} color={COLOR.wood} />
      <Box at={[-0.19, 0.37, 0.27]} size={[0.26, 0.04, 0.31]} color={COLOR.cream} />
    </group>
  )
}

export function OfficeFurniture() {
  return (
    <>
      <Box at={[0, -0.42, 0]} size={[20.6, 0.45, 13.75]} color="#313d53" shadow={false} />
      <Box at={[0, -0.15, 0]} size={[20.25, 0.30, 13.45]} color={COLOR.floor} />
      {Array.from({ length: 20 }, (_, index) => (
        <Box key={index} at={[-9.6 + index * 1.01, 0.001, 0]} size={[0.015, 0.002, 13.30]} color={COLOR.floorLine} shadow={false} />
      ))}
      <Windows />
      <Box at={[-7.22, 0.015, -3.72]} size={[4.88, 0.025, 4.86]} color="#a9bfc9" />
      <GlassWall x={-4.8} z={-3.88} length={4.46} rotation={Math.PI / 2} />
      <GlassWall x={-8.82} z={-1.29} length={1.62} />
      <GlassWall x={-5.65} z={-1.29} length={1.69} />
      {CUPBOARDS.map(cupboard => <Shelf key={cupboard.x} {...cupboard} />)}
      <Box at={[0, 0.012, -0.25]} size={[9.75, 0.021, 7.85]} color="#eee9dd" />
      <Box at={[-4.91, 0.025, 3.49]} size={[0.08, 0.025, 3.95]} color={COLOR.wall} />
      <Meeting />
      <Kitchen />
      <Lounge />
      {[[-9.1, -5.76, 1.05], [-9.0, 5.5, 1.0], [9.45, 4.5, 1.05], [9.48, -5.95, 1.06], [4.95, -5.9, 0.85]].map(([x, z, scale]) => (
        <Plant key={x} x={x} z={z} scale={scale} />
      ))}
      {[-2.9, -0.98, 0.98, 2.9].map(x => (
        <Workstation key={x} spot={{ x, z: 4.35, turn: 0 }} reserved />
      ))}
    </>
  )
}
