# 如何取回、核对和继续存放

本批归档目录为 experiments/evidence-20261203。使用本次交付记录中的精确提交或归档标签。完整仓库已有时只取缺失对象。需要新副本时可按下列步骤只检出本目录。要求 Git、Python 3.11 和可访问 GitHub 的网络。取回后校验与源码还原可在本机完成，部分克隆缺对象时 Git 仍需联网。

```powershell
$env:GIT_LFS_SKIP_SMUDGE='1'
git clone --filter=blob:none --no-checkout https://github.com/awa606/medical_record_agent.git mra-recovery
cd mra-recovery
git sparse-checkout init --cone
git sparse-checkout set experiments/evidence-20261203
git checkout --detach evidence-20261203-r1
cd experiments/evidence-20261203
python -X utf8 verify.py
python -X utf8 snapshot/restore.py ../.. ../../../restored-source-r1
```

最后一步只向全新目录写文件。还原器使用临时索引，读取公开基线 0191728eb80929158523d96e8b0a8025ffa3eff2，应用差异，按清单还原换行并逐文件校验。它不修改现有工作区、启动服务或还原登录数据。该基线用于节省存储。真实联调源码以还原后的文件摘要为准。课程答辩服务与隔离候选分开管理。

## 每轮版本规则

1. 对新批次使用独立编号。保留首次失败及原有评分。对代码、原创开发题、允许公开的标注、规则差异、脱敏结果和恢复说明使用 Git。每次结果必须绑定输入版本、代码、运行配置、自动结果、规则动作和人工修订。未测填未测。
2. 同一内容按 SHA256 引用同一份原件。只在重要历史节点保存需要完整下载的二进制，使用非最新、预发布的 Release。沿用历史包的小分片及原件校验清单。普通小改只保存 Git 差异。不要用临时 CI 产物代替长期备份。
3. 原始问诊、音频、声纹、个体反馈、密钥、会话、数据库和授权不明材料禁止公开。仅有哈希不能恢复内容。需要保留且不可公开的材料须另有经授权的私有加密备份；未完成前保留本地原件。
4. 删除旧包前核对全部远端字节并实际恢复，检查运行与回退引用，再复查本地哈希。混合目录不得整删。保留使用中的包、开发环境、故障最小证据和必要回退。无需删除时可对大文本做可逆的文件系统透明压缩。
5. 一份归档的证据状态与产品放行独立。新资料全部先作候选；尚未验证的代码不得进入默认部署。

[十月历史归档与恢复附件](https://github.com/awa606/medical_record_agent/releases/tag/archive-medilisten-20261021-02) 的恢复方式见仓库 docs/runbooks/20261021_release_archive_restore.md。按清单只取需要的分片。首次中断的 01 包不能作为恢复来源。
