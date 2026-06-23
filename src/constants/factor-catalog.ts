export interface FactorCatalogItem {
  value: string
  label: string
  description: string
  category: string
  formula?: string
  implemented: boolean
}

/**
 * WorldQuant Alpha101 因子目录
 * 来源：101 Formulaic Alphas (Zura Kakushadze, 2015)
 * 后端实现：backend/easyxt_core/alpha_factors/alpha101_complete.py
 */
export const FACTOR_CATALOG: FactorCatalogItem[] = [
  {
    value: 'alpha001',
    label: 'Alpha#1 - 动量/波动',
    description: '收益率小于0时用波动率替代价格，取时序最大值排名减0.5。',
    category: '动量类',
    formula: '(rank(Ts_ArgMax(SignedPower(((returns<0)?stddev(returns,20):close),2.),5))-0.5)',
    implemented: true
  },
  {
    value: 'alpha002',
    label: 'Alpha#2 - 量价相关',
    description: '成交量变化排名与日内收益率排名的滚动相关性取负。',
    category: '量价类',
    formula: '(-1*correlation(rank(delta(log(volume),2)),rank(((close-open)/open)),6))',
    implemented: true
  },
  {
    value: 'alpha003',
    label: 'Alpha#3 - 开盘量价',
    description: '开盘价排名与成交量排名的相关性取负。',
    category: '量价类',
    formula: '(-1*correlation(rank(open),rank(volume),10))',
    implemented: true
  },
  {
    value: 'alpha004',
    label: 'Alpha#4 - 低价时序排名',
    description: '低价排名的时序排名取负。',
    category: '动量类',
    formula: '(-1*Ts_Rank(rank(low),9))',
    implemented: true
  },
  {
    value: 'alpha005',
    label: 'Alpha#5 - VWAP偏离',
    description: '开盘与VWAP差的排名乘以收盘与VWAP差绝对值排名的负值。',
    category: '量价类',
    formula: '(rank((open-(sum(vwap,10)/10)))*(-1*abs(rank((close-vwap)))))',
    implemented: true
  },
  {
    value: 'alpha006',
    label: 'Alpha#6 - 开盘量相关',
    description: '开盘价与成交量的滚动相关性取负。',
    category: '量价类',
    formula: '(-1*correlation(open,volume,10))',
    implemented: true
  },
  {
    value: 'alpha007',
    label: 'Alpha#7 - 放量动量',
    description: '当成交量超过20日均量时用时序排名反转，否则输出-1。',
    category: '量价类',
    formula: '((adv20<volume)?((-1*ts_rank(abs(delta(close,7)),60))*sign(delta(close,7))):(-1*1))',
    implemented: true
  },
  {
    value: 'alpha008',
    label: 'Alpha#8 - 开盘收益积',
    description: '开盘价和收益率5日累积乘积的变化排名取负。',
    category: '动量类',
    formula: '(-1*rank(((sum(open,5)*sum(returns,5))-delay((sum(open,5)*sum(returns,5)),10))))',
    implemented: true
  },
  {
    value: 'alpha009',
    label: 'Alpha#9 - 价格变化方向',
    description: '基于5日窗口价格变化方向自适应决定当日变化方向的符号。',
    category: '动量类',
    formula:
      '((0<ts_min(delta(close,1),5))?delta(close,1):((ts_max(delta(close,1),5)<0)?delta(close,1):(-1*delta(close,1))))',
    implemented: true
  },
  {
    value: 'alpha010',
    label: 'Alpha#10 - 价格变化排名',
    description: 'Alpha009的排名版本，对自适应价格变化进行截面排名。',
    category: '动量类',
    formula:
      'rank(((0<ts_min(delta(close,1),4))?delta(close,1):((ts_max(delta(close,1),4)<0)?delta(close,1):(-1*delta(close,1)))))',
    implemented: true
  },
  {
    value: 'alpha011',
    label: 'Alpha#11 - VWAP极值量',
    description: 'VWAP与收盘差的时序极值排名之和乘以成交量变化排名。',
    category: '量价类',
    formula: '((rank(ts_max((vwap-close),3))+rank(ts_min((vwap-close),3)))*rank(delta(volume,3)))',
    implemented: true
  },
  {
    value: 'alpha012',
    label: 'Alpha#12 - 量价反向',
    description: '成交量变化符号与价格变化取负的乘积。',
    category: '量价类',
    formula: '(sign(delta(volume,1))*(-1*delta(close,1)))',
    implemented: true
  },
  {
    value: 'alpha013',
    label: 'Alpha#13 - 价量协方差',
    description: '收盘价排名与成交量排名的5日协方差排名取负。',
    category: '量价类',
    formula: '(-1*rank(covariance(rank(close),rank(volume),5)))',
    implemented: true
  },
  {
    value: 'alpha014',
    label: 'Alpha#14 - 收益变化量价',
    description: '收益率3日变化排名取负乘以开盘量相关性。',
    category: '量价类',
    formula: '((-1*rank(delta(returns,3)))*correlation(open,volume,10))',
    implemented: true
  },
  {
    value: 'alpha015',
    label: 'Alpha#15 - 高价量相关',
    description: '高价与成交量3日相关性排名的3日加总取负。',
    category: '量价类',
    formula: '(-1*sum(rank(correlation(rank(high),rank(volume),3)),3))',
    implemented: true
  },
  {
    value: 'alpha016',
    label: 'Alpha#16 - 高价量协方差',
    description: '高价排名与成交量排名5日协方差排名取负。',
    category: '量价类',
    formula: '(-1*rank(covariance(rank(high),rank(volume),5)))',
    implemented: true
  },
  {
    value: 'alpha017',
    label: 'Alpha#17 - 多重时序排名',
    description: '收盘时序排名×差分×相对成交量时序排名，三重乘积取负。',
    category: '动量类',
    formula:
      '(((-1*rank(ts_rank(close,10)))*rank(delta(delta(close,1),1)))*rank(ts_rank((volume/adv20),5)))',
    implemented: true
  },
  {
    value: 'alpha018',
    label: 'Alpha#18 - 开收波动相关',
    description: '绝对开收差波动率、开收差与开收相关性三项之和的排名取负。',
    category: '波动类',
    formula: '(-1*rank(((stddev(abs((close-open)),5)+(close-open))+correlation(close,open,10))))',
    implemented: true
  },
  {
    value: 'alpha019',
    label: 'Alpha#19 - 长期动量',
    description: '7日收益方向符号取负乘以长期收益率累积排名。',
    category: '动量类',
    formula: '((-1*sign(((close-delay(close,7))+delta(close,7))))*(1+rank((1+sum(returns,250)))))',
    implemented: true
  },
  {
    value: 'alpha020',
    label: 'Alpha#20 - 开盘跳空',
    description: '开盘与昨日高/收/低差值的三个排名取负乘积。',
    category: '动量类',
    formula:
      '(((-1*rank((open-delay(high,1))))*rank((open-delay(close,1))))*rank((open-delay(low,1))))',
    implemented: true
  },
  {
    value: 'alpha021',
    label: 'Alpha#21 - 均线突破',
    description: '收盘均线与标准差组合的突破判断，结合成交量比。',
    category: '趋势类',
    formula:
      '((((sum(close,8)/8)+stddev(close,8))<(sum(close,2)/2))?(-1*1):(((sum(close,2)/2)<((sum(close,8)/8)-stddev(close,8)))?1:(((1<(volume/adv20))||((volume/adv20)==1))?1:(-1*1))))',
    implemented: true
  },
  {
    value: 'alpha022',
    label: 'Alpha#22 - 高价量相关变化',
    description: '高价量5日相关性的5日变化乘以收盘波动率排名取负。',
    category: '量价类',
    formula: '(-1*(delta(correlation(high,volume,5),5)*rank(stddev(close,20))))',
    implemented: true
  },
  {
    value: 'alpha023',
    label: 'Alpha#23 - 高价均值突破',
    description: '当高价高于20日均值时，高价2日变化取负。',
    category: '趋势类',
    formula: '(((sum(high,20)/20)<high)?(-1*delta(high,2)):0)',
    implemented: true
  },
  {
    value: 'alpha024',
    label: 'Alpha#24 - 长期均线趋势',
    description: '100日均价趋势变化，决定用最低价偏离还是3日价格变化。',
    category: '趋势类',
    formula:
      '((((delta((sum(close,100)/100),100)/delay(close,100))<0.05)||((delta((sum(close,100)/100),100)/delay(close,100))==0.05))?(-1*(close-ts_min(close,100))):(-1*delta(close,3)))',
    implemented: true
  },
  {
    value: 'alpha025',
    label: 'Alpha#25 - 多因子乘积',
    description: '收益率、均量、VWAP与高收差的四因子排名乘积。',
    category: '量价类',
    formula: 'rank(((((-1*returns)*adv20)*vwap)*(high-close)))',
    implemented: true
  },
  {
    value: 'alpha026',
    label: 'Alpha#26 - 量价时序相关',
    description: '成交量与高价时序排名5日相关性的3日最大值取负。',
    category: '量价类',
    formula: '(-1*ts_max(correlation(ts_rank(volume,5),ts_rank(high,5),5),3))',
    implemented: true
  },
  {
    value: 'alpha027',
    label: 'Alpha#27 - 量VWAP相关',
    description: '成交量与VWAP相关性2日均值排名超0.5时取-1，否则取1。',
    category: '量价类',
    formula: '((0.5<rank((sum(correlation(rank(volume),rank(vwap),6),2)/2.0)))?(-1*1):1)',
    implemented: true
  },
  {
    value: 'alpha028',
    label: 'Alpha#28 - 量低价相关缩放',
    description: '均量与低价相关性加中间价偏离收盘的标准化结果。',
    category: '量价类',
    formula: 'scale(((correlation(adv20,low,5)+((high+low)/2))-close))',
    implemented: true
  },
  {
    value: 'alpha029',
    label: 'Alpha#29 - 复合时序因子',
    description: '多层嵌套排名的时序最小值与滞后收益率时序排名之和。',
    category: '动量类',
    formula:
      '(min(product(rank(rank(scale(log(sum(ts_min(rank(rank((-1*rank(delta((close-1),5))))),2),1))))),1),5)+ts_rank(delay((-1*returns),6),5))',
    implemented: true
  },
  {
    value: 'alpha030',
    label: 'Alpha#30 - 价格方向量比',
    description: '3日连续价格变化符号之和的反转排名乘以5日/20日量比。',
    category: '量价类',
    formula:
      '(((1.0-rank(((sign((close-delay(close,1)))+sign((delay(close,1)-delay(close,2))))+sign((delay(close,2)-delay(close,3))))))*sum(volume,5))/sum(volume,20))',
    implemented: true
  },
  {
    value: 'alpha031',
    label: 'Alpha#31 - 衰减排名综合',
    description: '10日衰减线性排名加3日价格变化取负，加均量低价相关缩放符号。',
    category: '动量类',
    formula:
      '((rank(rank(rank(decay_linear((-1*rank(rank(delta(close,10)))),10))))+rank((-1*delta(close,3))))+sign(scale(correlation(adv20,low,12))))',
    implemented: true
  },
  {
    value: 'alpha032',
    label: 'Alpha#32 - 均线VWAP相关',
    description: '7日均线偏离缩放加VWAP与5日前收盘价相关性缩放×20。',
    category: '趋势类',
    formula: '(scale(((sum(close,7)/7)-close))+(20*scale(correlation(vwap,delay(close,5),230))))',
    implemented: true
  },
  {
    value: 'alpha033',
    label: 'Alpha#33 - 开收比反转',
    description: '1减开收比的幂次排名取负。',
    category: '动量类',
    formula: 'rank((-1*((1-(open/close))^1)))',
    implemented: true
  },
  {
    value: 'alpha034',
    label: 'Alpha#34 - 波动相对排名',
    description: '5日波动率相对20日波动率的排名加1日价格变化排名。',
    category: '波动类',
    formula: 'rank(((1-rank((stddev(returns,2)/stddev(returns,5))))+(1-rank(delta(close,1)))))',
    implemented: true
  },
  {
    value: 'alpha035',
    label: 'Alpha#35 - 时序排名三因子',
    description: '成交量时序排名与价格时序排名乘积乘以收益率时序排名。',
    category: '量价类',
    formula: '((Ts_Rank(volume,32)*(1-Ts_Rank(((close+high)-low),16)))*(1-Ts_Rank(returns,32)))',
    implemented: true
  },
  {
    value: 'alpha036',
    label: 'Alpha#36 - 开收量VWAP综合',
    description: '多组量价相关性的加权综合，含VWAP和返回率。',
    category: '量价类',
    formula:
      '(((((2.21*rank(correlation((close-open),delay(volume,1),15)))+(0.7*rank((open-close))))+(0.73*rank(Ts_Rank(delay((-1*returns),6),5))))+(rank(abs(correlation(vwap,adv20,6))))+(0.6*rank((((sum(close,200)/200)-open)*(close-open)))))',
    implemented: true
  },
  {
    value: 'alpha037',
    label: 'Alpha#37 - 开盘延迟相关',
    description: '1日开盘价变化与10日前开盘价相关性排名加开收方向排名。',
    category: '动量类',
    formula: '(rank(correlation(delay((open-close),1),close,200))+rank((open-close)))',
    implemented: true
  },
  {
    value: 'alpha038',
    label: 'Alpha#38 - 时序排名反转',
    description: '10日收盘时序排名取负乘以收盘/开盘比排名取负。',
    category: '动量类',
    formula: '((-1*rank(Ts_Rank(close,10)))*(rank((close/open))))',
    implemented: true
  },
  {
    value: 'alpha039',
    label: 'Alpha#39 - 衰减量动量',
    description: '衰减线性量排名与长期收益率排名的乘积，取负。',
    category: '量价类',
    formula:
      '((-1*rank((delta(close,7)*(1-rank(decay_linear((volume/adv20),9))))))*((1+rank(sum(returns,250)))))',
    implemented: true
  },
  {
    value: 'alpha040',
    label: 'Alpha#40 - 高价波动量相关',
    description: '10日高价标准差排名乘以高价量相关性取负。',
    category: '量价类',
    formula: '((-1*rank(stddev(high,10)))*correlation(high,volume,10))',
    implemented: true
  },
  {
    value: 'alpha041',
    label: 'Alpha#41 - 高低VWAP几何',
    description: '高低价几何均值与VWAP差的幂次。',
    category: '量价类',
    formula: '(((high*low)^0.5)-vwap)',
    implemented: true
  },
  {
    value: 'alpha042',
    label: 'Alpha#42 - VWAP收盘排名',
    description: 'VWAP减收盘价排名与VWAP加收盘价排名之比。',
    category: '量价类',
    formula: '(rank((vwap-close))/(rank((vwap+close))))',
    implemented: true
  },
  {
    value: 'alpha043',
    label: 'Alpha#43 - 放量动量时序',
    description: '相对成交量20日时序排名乘以价格变化时序排名取负。',
    category: '量价类',
    formula: '(ts_rank((volume/adv20),20)*ts_rank((-1*delta(close,7)),8))',
    implemented: true
  },
  {
    value: 'alpha044',
    label: 'Alpha#44 - 高价量相关',
    description: '高价与成交量5日相关性排名取负。',
    category: '量价类',
    formula: '(-1*correlation(high,rank(volume),5))',
    implemented: true
  },
  {
    value: 'alpha045',
    label: 'Alpha#45 - 多日收盘延迟相关',
    description: '5日收盘均值与多日滞后收盘的相关性排名取负，含成交量相关。',
    category: '量价类',
    formula:
      '(-1*((rank((sum(delay(close,5),20)/20))*correlation(close,volume,2))*rank(correlation(sum(close,5),sum(close,20),2))))',
    implemented: true
  },
  {
    value: 'alpha046',
    label: 'Alpha#46 - 中期均线偏离',
    description: '基于20日区间内收盘价偏离中期均值的方向判断。',
    category: '趋势类',
    formula:
      '((0.25<(((delay(close,20)-delay(close,10))/10)-((delay(close,10)-close)/10)))?(-1*1):(((((delay(close,20)-delay(close,10))/10)-((delay(close,10)-close)/10))<0)?1:(-1*1*(close-delay(close,1)))))',
    implemented: true
  },
  {
    value: 'alpha047',
    label: 'Alpha#47 - 高价VWAP量综合',
    description: '高价倒数排名乘以VWAP×成交量/累计量，再减高价20日均线排名。',
    category: '量价类',
    formula:
      '((((rank((1/close))*volume)/adv20)*(high*rank((high-close)))/(sum(high,5)/5))-rank((vwap-delay(vwap,5))))',
    implemented: true
  },
  {
    value: 'alpha048',
    label: 'Alpha#48 - 工业相关因子',
    description: '收盘价变化与成交量相关性的行业内排名组合因子。',
    category: '量价类',
    formula:
      'indneutralize(((correlation(delta(close,1),delta(delay(close,1),1),250)*delta(close,1))/close),IndClass.subindustry)',
    implemented: true
  },
  {
    value: 'alpha049',
    label: 'Alpha#49 - 长期均线方向',
    description: '20日内收盘价较中期均线的趋势方向判断。',
    category: '趋势类',
    formula:
      '(((((delay(close,20)-delay(close,10))/10)-((delay(close,10)-close)/10))<(-1*0.1))?1:(-1*1*(close-delay(close,1))))',
    implemented: true
  },
  {
    value: 'alpha050',
    label: 'Alpha#50 - 量VWAP相关变化',
    description: '成交量与VWAP相关性的时序最大值排名取负。',
    category: '量价类',
    formula: '(-1*ts_max(rank(correlation(rank(volume),rank(vwap),5)),5))',
    implemented: true
  },
  {
    value: 'alpha051',
    label: 'Alpha#51 - 延迟收盘趋势',
    description: '与Alpha049类似，基于20日内收盘价趋势变化的方向判断。',
    category: '趋势类',
    formula:
      '(((((delay(close,20)-delay(close,10))/10)-((delay(close,10)-close)/10))<(-1*0.05))?1:(-1*1*(close-delay(close,1))))',
    implemented: true
  },
  {
    value: 'alpha052',
    label: 'Alpha#52 - 低价量极值',
    description: '5日低价下行幅度时序排名乘以成交量比，加低价变化排名。',
    category: '量价类',
    formula:
      '((((-1*ts_min(low,5))+delay(ts_min(low,5),5))*rank(((sum(returns,240)-sum(returns,20))/220)))*ts_rank(volume,5))',
    implemented: true
  },
  {
    value: 'alpha053',
    label: 'Alpha#53 - 高低价变化',
    description: '高低价相对收盘变化的比率乘以-1。',
    category: '动量类',
    formula: '(-1*delta((((close-low)-(high-close))/(close-low)),9))',
    implemented: true
  },
  {
    value: 'alpha054',
    label: 'Alpha#54 - 开盘高低价乘积',
    description: '开收差的幂次除以高低收三价乘积排名取负。',
    category: '动量类',
    formula: '((-1*(low-close))*((open^5)/((close-high)*(close^4))))',
    implemented: true
  },
  {
    value: 'alpha055',
    label: 'Alpha#55 - 价格区间量相关',
    description: '收盘在高低区间位置排名与成交量排名的相关性取负。',
    category: '量价类',
    formula:
      '(-1*correlation(rank(((close-ts_min(low,12))/(ts_max(high,12)-ts_min(low,12)))),rank(volume),6))',
    implemented: true
  },
  {
    value: 'alpha056',
    label: 'Alpha#56 - 收益量综合',
    description: '收益率10日加总排名乘以成交量相关性排名的幂次。',
    category: '量价类',
    formula: '(0-(1*(rank((sum(returns,10)/sum(sum(returns,2),3)))*rank((returns*cap)))))',
    implemented: true
  },
  {
    value: 'alpha057',
    label: 'Alpha#57 - 收盘VWAP区间',
    description: '收盘在近期高低VWAP区间内的位置时序排名。',
    category: '量价类',
    formula: '(0-(1*((close-vwap)/(decay_linear(rank(ts_argmax(close,30)),2)))))',
    implemented: true
  },
  {
    value: 'alpha058',
    label: 'Alpha#58 - 行业中性量价',
    description: '行业中性化的成交量与VWAP相关性时序排名。',
    category: '量价类',
    formula:
      '(-1*Ts_Rank(decay_linear(correlation(IndNeutralize(vwap,IndClass.sector),volume,3.7726),4.8611),6.0019))',
    implemented: true
  },
  {
    value: 'alpha059',
    label: 'Alpha#59 - 行业中性价格',
    description: '行业中性化的VWAP加权时序排名。',
    category: '量价类',
    formula:
      '(-1*Ts_Rank(decay_linear(correlation(IndNeutralize(((vwap*0.728317)+(vwap*(1-0.728317))),IndClass.industry),volume,4.25197),16.2289),8.19648))',
    implemented: true
  },
  {
    value: 'alpha060',
    label: 'Alpha#60 - 收盘区间成交量',
    description: '价格在高低区间位置乘以成交量的时序排名取负。',
    category: '量价类',
    formula:
      '(0-(1*((2*scale(rank(((((close-low)-(high-close))/(high-low))*volume))))-(scale(rank(ts_argmax(close,10)))))))',
    implemented: true
  },
  {
    value: 'alpha061',
    label: 'Alpha#61 - VWAP均量比较',
    description: 'VWAP小于均量时的滚动最小值排名。',
    category: '量价类',
    formula: '(rank((vwap-ts_min(vwap,16.1219)))<rank(correlation(vwap,adv180,17.9282)))',
    implemented: true
  },
  {
    value: 'alpha062',
    label: 'Alpha#62 - 开盘量VWAP综合',
    description: '开盘与成交量相关性排名加开盘与VWAP的多价格相关组合。',
    category: '量价类',
    formula:
      '((rank(correlation(vwap,sum(adv20,22.4101),9.91009))<rank(((rank(open)+rank(open))<(rank(((high+low)/2))+rank(high)))))*-1)',
    implemented: true
  },
  {
    value: 'alpha063',
    label: 'Alpha#63 - 行业中性VWAP',
    description: '行业中性VWAP的衰减相关性时序排名取负。',
    category: '量价类',
    formula:
      '(rank(decay_linear(delta(IndNeutralize(close,IndClass.industry),2.25164),8.22237))-rank(decay_linear(correlation(((vwap*0.318108)+(open*(1-0.318108))),sum(adv180,37.2467),13.557),12.2883)))',
    implemented: true
  },
  {
    value: 'alpha064',
    label: 'Alpha#64 - 量价综合相关',
    description: '高低价矩阵均值与VWAP相关性排名乘以量价相关性排名。',
    category: '量价类',
    formula:
      '((rank(correlation(sum(((open*0.178404)+(low*(1-0.178404))),12.7054),sum(adv120,12.7054),16.6208))<rank(delta(((((high+low)/2)*0.178404)+(vwap*(1-0.178404))),3.69741)))*-1)',
    implemented: true
  },
  {
    value: 'alpha065',
    label: 'Alpha#65 - 开盘VWAP均量相关',
    description: '加权开盘价与均量相关性排名小于开盘收盘排名比较。',
    category: '量价类',
    formula:
      '((rank(correlation(((open*0.00817205)+(vwap*(1-0.00817205))),sum(adv60,8.6911),6.40374))<rank((open-ts_min(open,13.635))))*-1)',
    implemented: true
  },
  {
    value: 'alpha066',
    label: 'Alpha#66 - 开盘衰减因子',
    description: '开盘价的衰减线性与VWAP区间组合的排名取负。',
    category: '动量类',
    formula:
      '((rank(decay_linear(delta(vwap,3.51013),7.23052))+Ts_Rank(decay_linear(((((low*0.96633)+(low*(1-0.96633)))-vwap)/(open-((high+low)/2))),11.4157),6.72611))*-1)',
    implemented: true
  },
  {
    value: 'alpha067',
    label: 'Alpha#67 - 行业高价排名',
    description: '行业中性化高价排名的衰减时序排名取负。',
    category: '量价类',
    formula:
      '((rank((high-ts_min(high,2.14593)))^rank(correlation(IndNeutralize(vwap,IndClass.sector),IndNeutralize(adv20,IndClass.subindustry),6.02936)))*-1)',
    implemented: true
  },
  {
    value: 'alpha068',
    label: 'Alpha#68 - 高价量极值',
    description: '高价时序排名乘以量价相关性排名，取负。',
    category: '量价类',
    formula:
      '((Ts_Rank(correlation(rank(high),rank(adv15),8.91644),13.9333)<rank(delta(((close*0.518371)+(low*(1-0.518371))),1.06157)))*-1)',
    implemented: true
  },
  {
    value: 'alpha069',
    label: 'Alpha#69 - 行业中性最大值',
    description: '行业中性化VWAP的时序最大值排名的幂次取负。',
    category: '量价类',
    formula:
      '((rank(ts_max(delta(IndNeutralize(vwap,IndClass.industry),2.72412),4.79344))^Ts_Rank(correlation(((close*0.490655)+(vwap*(1-0.490655))),adv20,4.92416),9.0615))*-1)',
    implemented: true
  },
  {
    value: 'alpha070',
    label: 'Alpha#70 - 行业VWAP成交量',
    description: '行业中性化VWAP变化排名乘以量价相关时序排名的幂次。',
    category: '量价类',
    formula:
      '((rank(delta(vwap,1.29456))^Ts_Rank(correlation(IndNeutralize(close,IndClass.industry),adv50,17.8256),17.9171))*-1)',
    implemented: true
  },
  {
    value: 'alpha071',
    label: 'Alpha#71 - 多指标综合',
    description: '开盘收益率衰减时序排名与收盘VWAP量相关衰减时序排名取最大值。',
    category: '量价类',
    formula:
      'max(Ts_Rank(decay_linear(correlation(Ts_Rank(close,3.43976),Ts_Rank(adv180,12.0647),18.0175),4.20501),15.6948),Ts_Rank(decay_linear((rank(((low+open)-(vwap+vwap)))^2),16.4662),4.4388))',
    implemented: true
  },
  {
    value: 'alpha072',
    label: 'Alpha#72 - 高价量区间',
    description: '高价量相关性衰减排名除以高低区间衰减排名。',
    category: '量价类',
    formula:
      '(rank(decay_linear(correlation(((high+low)/2),adv40,8.93345),10.1519))/rank(decay_linear(correlation(Ts_Rank(vwap,3.72469),Ts_Rank(volume,18.5188),6.86671),2.95011)))',
    implemented: true
  },
  {
    value: 'alpha073',
    label: 'Alpha#73 - 量价衰减比较',
    description: '衰减线性最小值排名与时序衰减排名的最大值取负。',
    category: '量价类',
    formula:
      '(max(rank(decay_linear(delta(vwap,4.72775),2.91864)),Ts_Rank(decay_linear(((delta(((open*0.147155)+(low*(1-0.147155))),2.03608)/((open*0.147155)+(low*(1-0.147155))))*-1),3.33829),16.7411))*-1)',
    implemented: true
  },
  {
    value: 'alpha074',
    label: 'Alpha#74 - 高价量相关比较',
    description: '高价与均量相关性排名与VWAP综合相关性排名比较。',
    category: '量价类',
    formula:
      '((rank(correlation(close,sum(adv30,37.4843),15.1365))<rank(correlation(rank(((high*0.0261661)+(vwap*(1-0.0261661)))),rank(volume),11.4791)))*-1)',
    implemented: true
  },
  {
    value: 'alpha075',
    label: 'Alpha#75 - VWAP量比较',
    description: 'VWAP与均量相关性排名小于低价量相关性排名的比较。',
    category: '量价类',
    formula:
      '(rank(correlation(vwap,volume,4.24304))<rank(correlation(rank(low),rank(adv50),12.4413)))',
    implemented: true
  },
  {
    value: 'alpha076',
    label: 'Alpha#76 - 行业均量VWAP',
    description: '行业中性均量VWAP衰减的最大值与时序排名取负。',
    category: '量价类',
    formula:
      '(max(rank(decay_linear(delta(vwap,1.24383),11.8495)),Ts_Rank(decay_linear(Ts_Rank(correlation(IndNeutralize(low,IndClass.sector),adv81,8.14941),19.569),17.1543),19.383))*-1)',
    implemented: true
  },
  {
    value: 'alpha077',
    label: 'Alpha#77 - 高低VWAP区间',
    description: '高低均值与VWAP差的衰减排名和VWAP开盘相关衰减时序排名取最小值。',
    category: '量价类',
    formula:
      'min(rank(decay_linear(((((high+low)/2)+high)-(vwap+high)),20.0451)),rank(decay_linear(correlation(((high+low)/2),adv40,3.1614),5.64125)))',
    implemented: true
  },
  {
    value: 'alpha078',
    label: 'Alpha#78 - 低价量VWAP相关',
    description: '开低均值与均量相关性排名乘以VWAP量相关性排名的幂次。',
    category: '量价类',
    formula:
      '(rank(correlation(sum(((low*0.352233)+(vwap*(1-0.352233))),19.7428),sum(adv40,19.7428),6.83313))^rank(correlation(rank(vwap),rank(volume),5.77492)))',
    implemented: true
  },
  {
    value: 'alpha079',
    label: 'Alpha#79 - 行业中性量VWAP',
    description: '行业中性均量VWAP相关衰减与开盘变化排名的比较。',
    category: '量价类',
    formula:
      '(rank(delta(IndNeutralize(((close*0.60733)+(open*(1-0.60733))),IndClass.sector),1.23438))<rank(correlation(Ts_Rank(vwap,3.60973),Ts_Rank(adv150,9.18637),14.6644)))',
    implemented: true
  },
  {
    value: 'alpha080',
    label: 'Alpha#80 - 开盘行业排名',
    description: '行业中性开盘价变化排名的幂次取负。',
    category: '动量类',
    formula:
      '((rank(Sign(delta(IndNeutralize(((open*0.868128)+(high*(1-0.868128))),IndClass.industry),4.04545)))^Ts_Rank(correlation(high,adv10,5.11456),5.53756))*-1)',
    implemented: true
  },
  {
    value: 'alpha081',
    label: 'Alpha#81 - VWAP量衰减',
    description: 'VWAP量相关衰减时序排名取负。',
    category: '量价类',
    formula:
      '((rank(Log(product(rank((rank(correlation(vwap,sum(adv10,49.6054),8.47743))^4)),14.9655)))-rank(correlation(rank(vwap),rank(volume),5.07914)))*-1)',
    implemented: true
  },
  {
    value: 'alpha082',
    label: 'Alpha#82 - 行业均量开盘',
    description: '行业中性均量与开盘价相关性衰减的时序排名。',
    category: '量价类',
    formula:
      '(min(rank(decay_linear(delta(open,1.46063),14.8717)),Ts_Rank(decay_linear(correlation(IndNeutralize(volume,IndClass.sector),((open*0.634196)+(open*(1-0.634196))),17.4842),6.92131),13.4283))*-1)',
    implemented: true
  },
  {
    value: 'alpha083',
    label: 'Alpha#83 - 高低量VWAP综合',
    description: '高低价均值倒数与成交量的乘积排名乘以收盘VWAP比排名。',
    category: '量价类',
    formula:
      '((rank(delay(((high-low)/(sum(close,5)/5)),2))*rank(rank(volume)))/(((high-low)/(sum(close,5)/5))/(vwap-close)))',
    implemented: true
  },
  {
    value: 'alpha084',
    label: 'Alpha#84 - 收盘价时序位置',
    description: '近期收盘价相对历史区间的时序位置幂次取负。',
    category: '动量类',
    formula: 'SignedPower(Ts_Rank((vwap-ts_max(vwap,14.0325)),11.1725),delta(close,5.86383))',
    implemented: true
  },
  {
    value: 'alpha085',
    label: 'Alpha#85 - 高低量相关',
    description: '高低价与成交量相关性排名的幂次乘积。',
    category: '量价类',
    formula:
      '(rank(correlation(((high*0.876703)+(close*(1-0.876703))),adv30,9.61331))^rank(correlation(Ts_Rank(((high+low)/2),3.70596),Ts_Rank(volume,10.1595),7.11408)))',
    implemented: true
  },
  {
    value: 'alpha086',
    label: 'Alpha#86 - 收盘均量VWAP延迟',
    description: '收盘均量相关性排名与10日前VWAP相关性排名的差值。',
    category: '量价类',
    formula:
      '((Ts_Rank(correlation(close,sum(adv20,14.7444),6.00049),20.4195)<rank(((open+close)-(vwap+open))))*-1)',
    implemented: true
  },
  {
    value: 'alpha087',
    label: 'Alpha#87 - 衰减行业差',
    description: '行业VWAP均值的衰减线性时序排名与高低VWAP衰减排名取最大值。',
    category: '量价类',
    formula:
      '(max(rank(decay_linear(delta(((close*0.369701)+(vwap*(1-0.369701))),1.91233),2.65461)),Ts_Rank(decay_linear(abs(correlation(IndNeutralize(adv81,IndClass.industry),close,13.4132)),4.89768),14.4535))*-1)',
    implemented: true
  },
  {
    value: 'alpha088',
    label: 'Alpha#88 - 多价格衰减比',
    description: '均线偏离衰减排名与量价相关衰减时序排名取最小值。',
    category: '量价类',
    formula:
      'min(rank(decay_linear(((rank(open)+rank(low))-(rank(high)+rank(close))),8.06882)),Ts_Rank(decay_linear(correlation(Ts_Rank(close,8.44728),Ts_Rank(adv60,20.6966),8.01266),6.65053),2.61957))',
    implemented: true
  },
  {
    value: 'alpha089',
    label: 'Alpha#89 - 行业VWAP时序差',
    description: '行业中性VWAP与均量衰减相关的时序排名差值。',
    category: '量价类',
    formula:
      '(Ts_Rank(decay_linear(correlation(((low*0.967285)+(low*(1-0.967285))),adv10,6.94279),5.51607),3.79744)-Ts_Rank(decay_linear(delta(IndNeutralize(vwap,IndClass.industry),3.48158),10.1466),15.3012))',
    implemented: true
  },
  {
    value: 'alpha090',
    label: 'Alpha#90 - 量价极值比较',
    description: '收盘均量相关性排名小于最小低价排名的比较取负。',
    category: '量价类',
    formula:
      '((rank((close-ts_max(close,4.66719)))^Ts_Rank(correlation(IndNeutralize(adv40,IndClass.subindustry),low,5.38375),3.21856))*-1)',
    implemented: true
  },
  {
    value: 'alpha091',
    label: 'Alpha#91 - 行业低价极值',
    description: '行业中性均量与收盘相关性衰减时序排名取负。',
    category: '量价类',
    formula:
      '((Ts_Rank(decay_linear(decay_linear(correlation(IndNeutralize(close,IndClass.industry),volume,9.74928),16.398),3.83219),4.8667)-rank(decay_linear(correlation(vwap,adv30,4.01303),2.6809)))*-1)',
    implemented: true
  },
  {
    value: 'alpha092',
    label: 'Alpha#92 - 开盘收盘综合',
    description: '多指标衰减时序排名取最小值。',
    category: '量价类',
    formula:
      'min(Ts_Rank(decay_linear(((((high+low)/2)+(close*1))-(vwap+high)),14.7221),10.45),Ts_Rank(decay_linear(delta(((close*0.369701)+(vwap*(1-0.369701))),2.11696),15.38),4.37545))',
    implemented: true
  },
  {
    value: 'alpha093',
    label: 'Alpha#93 - 行业均量开盘相关',
    description: '行业中性均量开盘相关衰减时序排名。',
    category: '量价类',
    formula:
      '(Ts_Rank(decay_linear(correlation(IndNeutralize(vwap,IndClass.industry),adv81,17.4193),19.848),7.54455)/rank(decay_linear(delta(((close*0.524434)+(vwap*(1-0.524434))),2.77377),16.2664)))',
    implemented: true
  },
  {
    value: 'alpha094',
    label: 'Alpha#94 - VWAP极值量',
    description: 'VWAP最小值的偏离幂次乘以VWAP量相关时序排名的幂次取负。',
    category: '量价类',
    formula:
      '((rank((vwap-ts_min(vwap,11.5783)))^Ts_Rank(correlation(Ts_Rank(vwap,19.6462),Ts_Rank(adv60,4.02992),18.0926),2.70756))*-1)',
    implemented: true
  },
  {
    value: 'alpha095',
    label: 'Alpha#95 - 开盘量VWAP范围',
    description: '开盘与均量相关性排名小于高低收综合排名的比较。',
    category: '量价类',
    formula:
      '(rank((open-ts_min(open,12.4105)))<Ts_Rank(rank(correlation(sum(((high+low)/2),19.1351),sum(adv40,19.1351),12.8742)),11.7584))',
    implemented: true
  },
  {
    value: 'alpha096',
    label: 'Alpha#96 - 多重量价衰减',
    description: '收盘VWAP衰减时序排名与量价综合衰减排名取最大值取负。',
    category: '量价类',
    formula:
      '(max(Ts_Rank(decay_linear(correlation(rank(vwap),rank(volume),3.83878),4.16783),8.38151),Ts_Rank(decay_linear(Ts_ArgMax(correlation(Ts_Rank(close,7.45404),Ts_Rank(adv60,4.13242),3.65459),12.6556),14.0365),13.4143))*-1)',
    implemented: true
  },
  {
    value: 'alpha097',
    label: 'Alpha#97 - 行业低价量',
    description: '行业中性低价与均量相关的时序排名取负。',
    category: '量价类',
    formula:
      '((rank(decay_linear(delta(IndNeutralize(((low*0.721001)+(vwap*(1-0.721001))),IndClass.industry),3.3705),20.4523))<Ts_Rank(decay_linear(Ts_Rank(correlation(Ts_Rank(low,7.87871),Ts_Rank(adv60,17.255),4.97547),18.5925),15.7152),6.71659))*-1)',
    implemented: true
  },
  {
    value: 'alpha098',
    label: 'Alpha#98 - 开盘均量相关变化',
    description: '开盘均量相关性排名与均量VWAP相关加总排名的差值。',
    category: '量价类',
    formula:
      '(rank(decay_linear(correlation(vwap,sum(adv5,26.4719),4.58418),7.18088))-rank(decay_linear(Ts_Rank(Ts_ArgMin(correlation(rank(open),rank(adv15),20.8187),8.62571),6.95668),8.07206)))',
    implemented: true
  },
  {
    value: 'alpha099',
    label: 'Alpha#99 - 高低量相关',
    description: '高低均量相关性排名与均量量相关变化排名比较取负。',
    category: '量价类',
    formula:
      '((rank(correlation(sum(((high+low)/2),19.8975),sum(adv60,19.8975),8.8136))<rank(correlation(low,volume,6.28259)))*-1)',
    implemented: true
  },
  {
    value: 'alpha100',
    label: 'Alpha#100 - 行业中性多因子',
    description: '行业中性化多因子综合排名。',
    category: '量价类',
    formula:
      '(0-(1*(((1.5*scale(indneutralize(indneutralize(rank(((((close-low)-(high-close))/(high-low))*volume)),IndClass.subindustry),IndClass.subindustry)))-scale(indneutralize((correlation(close,rank(adv20),5)-rank(delta(close,3))),IndClass.subindustry)))*(volume/adv20))))',
    implemented: true
  },
  {
    value: 'alpha101',
    label: 'Alpha#101 - 开收高低比',
    description: '开收差除以高低差的绝对值，加收盘高价差的排名。',
    category: '动量类',
    formula: '((close-open)/((high-low)+0.001))',
    implemented: true
  }
]

export const FACTOR_CATALOG_MAP = Object.fromEntries(
  FACTOR_CATALOG.map((item) => [item.value, item])
) as Record<string, FactorCatalogItem>
