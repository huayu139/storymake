// 项目级插件：进入本目录（插件加载）时自动确保 Story Lab web 查看器在 0.0.0.0:8899 运行。
// 幂等：health 已通就跳过；否则调用 scripts/ensure-web.sh 后台启动。
// 失败只忽略，不阻断会话；下次进入或手动执行脚本会重试。

const HEALTH_URL = "http://127.0.0.1:8899/api/health"

export default {
  id: "storymake.auto-web",
  async setup(ctx: { location?: { directory?: string } }) {
    const dir = ctx?.location?.directory ?? process.cwd()

    try {
      const res = await fetch(HEALTH_URL, { signal: AbortSignal.timeout(1500) })
      if (res.ok) return () => {}
    } catch {
      // 服务未运行，继续启动
    }

    try {
      const { spawn } = await import("node:child_process")
      const child = spawn("bash", [`${dir}/scripts/ensure-web.sh`], {
        cwd: dir,
        detached: true,
        stdio: "ignore",
      })
      child.unref()
    } catch {
      // 启动失败不阻断会话
    }

    return () => {}
  },
}
