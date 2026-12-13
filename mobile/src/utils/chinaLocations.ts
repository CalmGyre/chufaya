/**
 * 全国主要城市与热门具体地点（景区/地标）精确 GCJ-02 坐标库与地点解析工具
 * 用于实现“精准点亮具体城市/景点坐标”，避免点亮单城却误亮整省。
 */

import { CHINA_CITY_SHAPES, type ChinaCityShape } from './chinaCityShapes'
import { shortProvinceName } from './chinaMapData'

export interface ChinaCityEntry {
  province: string
  city: string
  lng: number
  lat: number
}

export interface LandmarkSpotEntry {
  name: string
  lng: number
  lat: number
}

/** 覆盖全国 34 省级行政区的主要地级市与重点旅游城市精确坐标（GCJ-02） */
export const CHINA_CITY_DIRECTORY: ChinaCityEntry[] = [
  // 直辖市
  { province: '北京市', city: '北京市', lng: 116.407394, lat: 39.904211 },
  { province: '天津市', city: '天津市', lng: 117.200983, lat: 39.084158 },
  { province: '上海市', city: '上海市', lng: 121.473701, lat: 31.230416 },
  { province: '重庆市', city: '重庆市', lng: 106.551556, lat: 29.563009 },

  // 湖南省（重点细化地级市与热门旅游地）
  { province: '湖南省', city: '长沙市', lng: 112.938814, lat: 28.228209 },
  { province: '湖南省', city: '张家界市', lng: 110.479191, lat: 29.117096 },
  { province: '湖南省', city: '岳阳市', lng: 113.128958, lat: 29.357104 },
  { province: '湖南省', city: '衡阳市', lng: 112.5719, lat: 26.89384 },
  { province: '湖南省', city: '株洲市', lng: 113.133775, lat: 27.827827 },
  { province: '湖南省', city: '湘潭市', lng: 112.944049, lat: 27.829738 },
  { province: '湖南省', city: '常德市', lng: 111.698497, lat: 29.031673 },
  { province: '湖南省', city: '郴州市', lng: 113.014718, lat: 25.77051 },
  { province: '湖南省', city: '湘西土家族苗族自治州', lng: 109.738932, lat: 28.311734 },
  { province: '湖南省', city: '凤凰县', lng: 109.599229, lat: 27.948332 },
  { province: '湖南省', city: '邵阳市', lng: 111.467791, lat: 27.238893 },
  { province: '湖南省', city: '怀化市', lng: 110.0016, lat: 27.56974 },

  // 四川省
  { province: '四川省', city: '成都市', lng: 104.065735, lat: 30.659462 },
  { province: '四川省', city: '绵阳市', lng: 104.679127, lat: 31.46745 },
  { province: '四川省', city: '乐山市', lng: 103.765568, lat: 29.552106 },
  { province: '四川省', city: '阿坝藏族羌族自治州', lng: 102.22465, lat: 31.89941 },
  { province: '四川省', city: '甘孜藏族自治州', lng: 101.962311, lat: 30.04952 },
  { province: '四川省', city: '宜宾市', lng: 104.64284, lat: 28.751812 },

  // 浙江省
  { province: '浙江省', city: '杭州市', lng: 120.15507, lat: 30.274084 },
  { province: '浙江省', city: '宁波市', lng: 121.550357, lat: 29.874556 },
  { province: '浙江省', city: '温州市', lng: 120.699367, lat: 27.994267 },
  { province: '浙江省', city: '嘉兴市', lng: 120.755486, lat: 30.746129 },
  { province: '浙江省', city: '绍兴市', lng: 120.580364, lat: 30.030192 },
  { province: '浙江省', city: '舟山市', lng: 122.207216, lat: 29.985295 },

  // 江苏省
  { province: '江苏省', city: '南京市', lng: 118.796877, lat: 32.060255 },
  { province: '江苏省', city: '苏州市', lng: 120.585315, lat: 31.298886 },
  { province: '江苏省', city: '无锡市', lng: 120.31191, lat: 31.491169 },
  { province: '江苏省', city: '扬州市', lng: 119.412966, lat: 32.39421 },
  { province: '江苏省', city: '徐州市', lng: 117.284124, lat: 34.205768 },

  // 广东省
  { province: '广东省', city: '广州市', lng: 113.264385, lat: 23.129112 },
  { province: '广东省', city: '深圳市', lng: 114.057868, lat: 22.543099 },
  { province: '广东省', city: '珠海市', lng: 113.576726, lat: 22.270715 },
  { province: '广东省', city: '佛山市', lng: 113.121416, lat: 23.021548 },
  { province: '广东省', city: '汕头市', lng: 116.681972, lat: 23.354091 },
  { province: '广东省', city: '潮州市', lng: 116.622603, lat: 23.65695 },

  // 湖北省
  { province: '湖北省', city: '武汉市', lng: 114.305393, lat: 30.593099 },
  { province: '湖北省', city: '宜昌市', lng: 111.286471, lat: 30.691967 },
  { province: '湖北省', city: '恩施土家族苗族自治州', lng: 109.488172, lat: 30.272156 },
  { province: '湖北省', city: '襄阳市', lng: 112.122414, lat: 32.008988 },

  // 陕西省
  { province: '陕西省', city: '西安市', lng: 108.93977, lat: 34.341574 },
  { province: '陕西省', city: '延安市', lng: 109.489727, lat: 36.585455 },
  { province: '陕西省', city: '汉中市', lng: 107.023323, lat: 33.06748 },

  // 福建省
  { province: '福建省', city: '厦门市', lng: 118.089425, lat: 24.479833 },
  { province: '福建省', city: '福州市', lng: 119.296494, lat: 26.074507 },
  { province: '福建省', city: '泉州市', lng: 118.675675, lat: 24.874132 },

  // 云南省
  { province: '云南省', city: '昆明市', lng: 102.832891, lat: 24.880095 },
  { province: '云南省', city: '大理白族自治州', lng: 100.225668, lat: 25.589449 },
  { province: '云南省', city: '丽江市', lng: 100.22775, lat: 26.855047 },
  { province: '云南省', city: '西双版纳傣族自治州', lng: 100.797941, lat: 22.001724 },
  { province: '云南省', city: '迪庆藏族自治州', lng: 99.702234, lat: 27.826853 },

  // 海南省
  { province: '海南省', city: '三亚市', lng: 109.511909, lat: 18.252847 },
  { province: '海南省', city: '海口市', lng: 110.198293, lat: 20.044002 },

  // 山东省
  { province: '山东省', city: '青岛市', lng: 120.38264, lat: 36.067082 },
  { province: '山东省', city: '济南市', lng: 117.120098, lat: 36.6512 },
  { province: '山东省', city: '烟台市', lng: 121.447935, lat: 37.463822 },
  { province: '山东省', city: '威海市', lng: 122.12042, lat: 37.513068 },

  // 东北三省
  { province: '黑龙江省', city: '哈尔滨市', lng: 126.534967, lat: 45.803775 },
  { province: '黑龙江省', city: '漠河市', lng: 122.53621, lat: 52.97201 },
  { province: '吉林省', city: '长春市', lng: 125.323544, lat: 43.817071 },
  { province: '吉林省', city: '延边朝鲜族自治州', lng: 129.508946, lat: 42.891254 },
  { province: '辽宁省', city: '沈阳市', lng: 123.431474, lat: 41.805698 },
  { province: '辽宁省', city: '大连市', lng: 121.614682, lat: 38.914003 },

  // 华北 / 华中 / 华东 / 西南 / 西北其余省会与重点旅游城
  { province: '河北省', city: '石家庄市', lng: 114.51486, lat: 38.042307 },
  { province: '河北省', city: '秦皇岛市', lng: 119.600492, lat: 39.935377 },
  { province: '山西省', city: '太原市', lng: 112.548879, lat: 37.87059 },
  { province: '山西省', city: '大同市', lng: 113.300095, lat: 40.076816 },
  { province: '内蒙古自治区', city: '呼和浩特市', lng: 111.74918, lat: 40.842585 },
  { province: '内蒙古自治区', city: '呼伦贝尔市', lng: 119.765739, lat: 49.211572 },
  { province: '河南省', city: '郑州市', lng: 113.625368, lat: 34.7466 },
  { province: '河南省', city: '洛阳市', lng: 112.45404, lat: 34.619682 },
  { province: '河南省', city: '开封市', lng: 114.307582, lat: 34.797239 },
  { province: '安徽省', city: '合肥市', lng: 117.227239, lat: 31.820586 },
  { province: '安徽省', city: '黄山市', lng: 118.337476, lat: 29.714655 },
  { province: '江西省', city: '南昌市', lng: 115.858197, lat: 28.682892 },
  { province: '江西省', city: '景德镇市', lng: 117.17842, lat: 29.268836 },
  { province: '江西省', city: '九江市', lng: 116.001951, lat: 29.705103 },
  { province: '广西壮族自治区', city: '南宁市', lng: 108.366543, lat: 22.817002 },
  { province: '广西壮族自治区', city: '桂林市', lng: 110.290195, lat: 25.273566 },
  { province: '广西壮族自治区', city: '北海市', lng: 109.119854, lat: 21.481254 },
  { province: '贵州省', city: '贵阳市', lng: 106.630153, lat: 26.647661 },
  { province: '贵州省', city: '遵义市', lng: 106.927389, lat: 27.725654 },
  { province: '甘肃省', city: '兰州市', lng: 103.834303, lat: 36.061089 },
  { province: '甘肃省', city: '酒泉市', lng: 98.494411, lat: 39.732488 },
  { province: '甘肃省', city: '敦煌市', lng: 94.661964, lat: 40.142128 },
  { province: '青海省', city: '西宁市', lng: 101.778228, lat: 36.617144 },
  { province: '宁夏回族自治区', city: '银川市', lng: 106.230909, lat: 38.487193 },
  { province: '新疆维吾尔自治区', city: '乌鲁木齐市', lng: 87.616848, lat: 43.825592 },
  { province: '新疆维吾尔自治区', city: '伊犁哈萨克自治州', lng: 81.324096, lat: 43.916861 },
  { province: '新疆维吾尔自治区', city: '喀什地区', lng: 75.989755, lat: 39.4704 },
  { province: '西藏自治区', city: '拉萨市', lng: 91.17211, lat: 29.652491 },
  { province: '西藏自治区', city: '林芝市', lng: 94.36149, lat: 29.649128 },
  { province: '台湾省', city: '台北市', lng: 121.565418, lat: 25.032969 },
  { province: '香港特别行政区', city: '香港', lng: 114.169361, lat: 22.319304 },
  { province: '澳门特别行政区', city: '澳门', lng: 113.543873, lat: 22.198745 },
]

/** 热门城市的具体景区/地标精确坐标（用于精准地点点亮与拍照坐标补全） */
export const CITY_LANDMARK_SPOTS: Record<string, LandmarkSpotEntry[]> = {
  长沙: [
    { name: '橘子洲', lng: 112.961715, lat: 28.187236 },
    { name: '岳麓山', lng: 112.936902, lat: 28.181931 },
    { name: '五一广场', lng: 112.976542, lat: 28.195148 },
    { name: '太平老街', lng: 112.971832, lat: 28.193201 },
    { name: '湖南省博物院', lng: 112.993456, lat: 28.211621 },
  ],
  张家界: [
    { name: '武陵源', lng: 110.550312, lat: 29.345622 },
    { name: '天门山', lng: 110.479215, lat: 29.054712 },
  ],
  成都: [
    { name: '宽窄巷子', lng: 104.053156, lat: 30.663791 },
    { name: '锦里古街', lng: 104.049982, lat: 30.645512 },
    { name: '春熙路', lng: 104.081534, lat: 30.655822 },
    { name: '大熊猫基地', lng: 104.145689, lat: 30.737912 },
  ],
  北京: [
    { name: '故宫博物院', lng: 116.397026, lat: 39.918058 },
    { name: '天安门广场', lng: 116.397477, lat: 39.903738 },
    { name: '颐和园', lng: 116.275478, lat: 39.999982 },
    { name: '八达岭长城', lng: 116.016866, lat: 40.356888 },
  ],
  上海: [
    { name: '外滩', lng: 121.490317, lat: 31.239666 },
    { name: '陆家嘴', lng: 121.501654, lat: 31.238068 },
    { name: '武康路', lng: 121.436811, lat: 31.206378 },
    { name: '迪士尼度假区', lng: 121.657891, lat: 31.141328 },
  ],
  杭州: [
    { name: '西湖', lng: 120.148732, lat: 30.242945 },
    { name: '灵隐寺', lng: 120.101451, lat: 30.240812 },
    { name: '西溪湿地', lng: 120.062819, lat: 30.271932 },
  ],
  西安: [
    { name: '大唐不夜城', lng: 108.964201, lat: 34.212102 },
    { name: '钟鼓楼', lng: 108.947031, lat: 34.259429 },
    { name: '兵马俑', lng: 109.278489, lat: 34.384112 },
  ],
  重庆: [
    { name: '洪崖洞', lng: 106.579102, lat: 29.562211 },
    { name: '解放碑', lng: 106.577029, lat: 29.557121 },
    { name: '李子坝', lng: 106.536412, lat: 29.552819 },
  ],
  厦门: [
    { name: '鼓浪屿', lng: 118.067289, lat: 24.444621 },
    { name: '曾厝垵', lng: 118.122534, lat: 24.425811 },
    { name: '沙坡尾', lng: 118.086121, lat: 24.436812 },
  ],
  大理: [
    { name: '洱海', lng: 100.189234, lat: 25.786112 },
    { name: '大理古城', lng: 100.162891, lat: 25.693912 },
    { name: '双廊古镇', lng: 100.193812, lat: 25.910234 },
  ],
  三亚: [
    { name: '亚龙湾', lng: 109.635211, lat: 18.203912 },
    { name: '蜈支洲岛', lng: 109.763112, lat: 18.313421 },
    { name: '天涯海角', lng: 109.354812, lat: 18.294712 },
  ],
  青岛: [
    { name: '栈桥', lng: 120.319381, lat: 36.060912 },
    { name: '八大关', lng: 120.348912, lat: 36.051822 },
    { name: '五四广场', lng: 120.380211, lat: 36.063198 },
  ],
  哈尔滨: [
    { name: '中央大街', lng: 126.620391, lat: 45.774512 },
    { name: '圣索菲亚教堂', lng: 126.627491, lat: 45.769912 },
    { name: '冰雪大世界', lng: 126.557912, lat: 45.782411 },
  ],
  南京: [
    { name: '夫子庙', lng: 118.789112, lat: 32.020912 },
    { name: '中山陵', lng: 118.848291, lat: 32.058122 },
    { name: '玄武湖', lng: 118.795912, lat: 32.075211 },
  ],
  广州: [
    { name: '广州塔', lng: 113.32452, lat: 23.10647 },
    { name: '沙面岛', lng: 113.241912, lat: 23.109211 },
    { name: '永庆坊', lng: 113.237512, lat: 23.118192 },
  ],
  武汉: [
    { name: '黄鹤楼', lng: 114.302491, lat: 30.544612 },
    { name: '东湖风景区', lng: 114.407112, lat: 30.553219 },
  ],
  拉萨: [
    { name: '布达拉宫', lng: 91.117212, lat: 29.657912 },
    { name: '八廓街', lng: 91.132912, lat: 29.652411 },
  ],
  兰州: [
    { name: '中山桥', lng: 103.821312, lat: 36.063512 },
    { name: '黄河风情线', lng: 103.814211, lat: 36.062811 },
  ],
}

export function normalizeCityShortKey(city: string): string {
  const base = getBaseCityName(city)
  return base.replace(/(?:土家族苗族|藏族羌族|藏族|白族|傣族|朝鲜族|哈萨克)?自治州$|特别行政区$|地区$|[市县]$/, '')
}

/** 从「长沙市·橘子洲」提取基础城市名「长沙市」 */
export function getBaseCityName(cityOrSpot: string): string {
  const trimmed = (cityOrSpot || '').trim()
  const idx = trimmed.indexOf('·')
  return idx >= 0 ? trimmed.slice(0, idx).trim() : trimmed
}

/** 从「长沙市·橘子洲」提取具体地点名「橘子洲」 */
export function getSpotName(cityOrSpot: string): string {
  const trimmed = (cityOrSpot || '').trim()
  const idx = trimmed.indexOf('·')
  return idx >= 0 ? trimmed.slice(idx + 1).trim() : ''
}

/** 组合城市与具体地点名称，例如 长沙市 + 橘子洲 -> 长沙市·橘子洲 */
export function composeCitySpotName(city: string, spot?: string): string {
  const cleanCity = getBaseCityName(city)
  const cleanSpot = (spot || '').trim().replace(/^·+/, '')
  if (!cleanSpot) return cleanCity
  if (cleanCity === cleanSpot || cleanCity.endsWith(cleanSpot)) return cleanCity
  return `${cleanCity}·${cleanSpot}`
}

/** 地图上精简展示标签，例如「长沙市·橘子洲」->「长沙·橘子洲」，「长沙市」->「长沙」 */
export function formatMapLocationLabel(cityOrSpot: string): string {
  const baseShort = normalizeCityShortKey(cityOrSpot)
  const spot = getSpotName(cityOrSpot)
  return spot ? `${baseShort}·${spot}` : baseShort
}

/** 获取当前城市预设的热门具体地点 */
export function getLandmarksForCity(city: string): LandmarkSpotEntry[] {
  const key = normalizeCityShortKey(city)
  return CITY_LANDMARK_SPOTS[key] || []
}

/** 根据省份名获取该省全部真实地级市/自治州列表 */
export function getCitiesInProvince(province: string): ChinaCityShape[] {
  const provNorm = shortProvinceName((province || '').trim())
  if (!provNorm) return []
  return CHINA_CITY_SHAPES.filter((c) => shortProvinceName(c.province) === provNorm)
}

/** 全国 34 省级行政区有序清单（用于二级联动省份选择器） */
export const ALL_CHINA_PROVINCES: string[] = Array.from(
  new Set(CHINA_CITY_SHAPES.map((c) => c.province)),
)

/** 按关键词在全国 370 个市级行政区中检索城市（支持省/市全称或简称） */
export function searchChinaCities(keyword: string, limit = 12): ChinaCityShape[] {
  const q = keyword.trim().toLowerCase()
  if (!q) return []
  const results: ChinaCityShape[] = []
  for (const item of CHINA_CITY_SHAPES) {
    const shortName = normalizeCityShortKey(item.name).toLowerCase()
    const provLower = item.province.toLowerCase()
    const nameLower = item.name.toLowerCase()
    if (nameLower.includes(q) || shortName.includes(q) || provLower.includes(q)) {
      results.push(item)
      if (results.length >= limit) break
    }
  }
  return results
}

/** 匹配已点亮城市对应的真实市级行政区划多边形（以「市」为最小点亮单位） */
export function findCityShape(
  cityName: string,
  provinceName?: string,
  lng?: number | null,
  lat?: number | null,
): ChinaCityShape | null {
  const baseCity = getBaseCityName(cityName)
  const shortKey = normalizeCityShortKey(baseCity)
  const provNorm = provinceName ? shortProvinceName(provinceName.trim()) : ''

  // 1. 优先精确匹配全称（若提供省份则优先同省）
  if (baseCity) {
    const exactMatches = CHINA_CITY_SHAPES.filter((c) => c.name === baseCity)
    if (exactMatches.length === 1) return exactMatches[0]
    if (exactMatches.length > 1 && provNorm) {
      const sameProv = exactMatches.find((c) => shortProvinceName(c.province) === provNorm)
      if (sameProv) return sameProv
      return exactMatches[0]
    }
  }

  // 2. 按简称匹配（如「长沙」->「长沙市」、「大理」->「大理白族自治州」）
  if (shortKey) {
    const shortMatches = CHINA_CITY_SHAPES.filter((c) => {
      const cShort = normalizeCityShortKey(c.name)
      return cShort === shortKey || c.name.startsWith(shortKey)
    })
    if (shortMatches.length === 1) return shortMatches[0]
    if (shortMatches.length > 1) {
      if (provNorm) {
        const sameProv = shortMatches.find((c) => shortProvinceName(c.province) === provNorm)
        if (sameProv) return sameProv
      }
      return shortMatches[0]
    }
  }

  // 3. 若传入的是县级/景点名且带有坐标，自动归属到同省最近的市级区域块
  if (typeof lng === 'number' && typeof lat === 'number') {
    const pool = provNorm ? getCitiesInProvince(provinceName || '') : CHINA_CITY_SHAPES
    const candidates = pool.length > 0 ? pool : CHINA_CITY_SHAPES
    let best: ChinaCityShape | null = null
    let bestDist = Infinity
    for (const c of candidates) {
      const dist = (c.lng - lng) ** 2 + (c.lat - lat) ** 2
      if (dist < bestDist) {
        bestDist = dist
        best = c
      }
    }
    if (best) return best
  }

  return null
}

/** 根据省份、城市和具体地点，解析最精确的 GCJ-02 经纬度（覆盖全国 370 个市级行政区） */
export function resolvePreciseCoord(
  province: string,
  city: string,
  spot?: string,
): { lng: number; lat: number; matchedName: string } | null {
  const cityKey = normalizeCityShortKey(city)
  const spotTrim = (spot || getSpotName(city) || '').trim()

  // 1. 若提供了具体景点，优先匹配景点坐标（供照片墙拍照点位使用）
  if (spotTrim) {
    const spots = CITY_LANDMARK_SPOTS[cityKey] || []
    const matchedSpot = spots.find(
      (s) => s.name === spotTrim || s.name.includes(spotTrim) || spotTrim.includes(s.name),
    )
    if (matchedSpot) {
      return { lng: matchedSpot.lng, lat: matchedSpot.lat, matchedName: matchedSpot.name }
    }
  }

  // 2. 优先从全国 370 个真实市级行政区匹配
  if (cityKey) {
    const matchedShape = findCityShape(city, province)
    if (matchedShape) {
      return { lng: matchedShape.lng, lat: matchedShape.lat, matchedName: matchedShape.name }
    }

    const matchedCity = CHINA_CITY_DIRECTORY.find((item) => {
      const itemKey = normalizeCityShortKey(item.city)
      return item.city === getBaseCityName(city) || itemKey === cityKey
    })
    if (matchedCity) {
      return { lng: matchedCity.lng, lat: matchedCity.lat, matchedName: matchedCity.city }
    }
  }

  // 3. 兜底匹配同省省会/中心城市
  if (province.trim()) {
    const provCities = getCitiesInProvince(province)
    if (provCities.length > 0) {
      return { lng: provCities[0].lng, lat: provCities[0].lat, matchedName: provCities[0].name }
    }
  }

  return null
}

/** 根据地图点击位置（省 + 点击反投影经纬度），匹配该省最近的具体地级市 */
export function findNearestCityInProvince(
  province: string,
  lng: number,
  lat: number,
): ChinaCityEntry | null {
  const candidates = getCitiesInProvince(province)
  if (candidates.length === 0) return null
  let best = candidates[0]
  let bestDist = Infinity
  for (const c of candidates) {
    const dist = (c.lng - lng) ** 2 + (c.lat - lat) ** 2
    if (dist < bestDist) {
      bestDist = dist
      best = c
    }
  }
  return {
    province: best.province,
    city: best.name,
    lng: best.lng,
    lat: best.lat,
  }
}
